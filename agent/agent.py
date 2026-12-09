"""Orchestration: resolve the input token, gather every due-diligence
section from CoinGecko, compute derived statistics, and hand a structured
``TokenDossier`` to the report renderer.

Every gather step is fault-isolated: if one endpoint fails (rate limit,
401 for Onchain endpoints in public mode, missing fields, ...), the section
is recorded as a data gap with the reason instead of aborting the run.
Nothing is ever fabricated -- missing data is reported as missing.
"""

from __future__ import annotations

import math
import re
import statistics
from dataclasses import dataclass, field
from typing import Any, Optional

from .coingecko_client import ApiResult, CoinGeckoClient, CoinGeckoError

BASE58_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")


def looks_like_solana_address(value: str) -> bool:
    """Heuristic: base58, 32-44 chars, and no '-' (coin ids often have one)."""
    return bool(BASE58_RE.match(value)) and "-" not in value


@dataclass
class Section:
    """One report section: extracted facts + provenance + optional gap note."""

    data: dict = field(default_factory=dict)
    sources: list = field(default_factory=list)  # list[ApiResult]
    gap: Optional[str] = None  # human-readable reason when data is missing


@dataclass
class TokenDossier:
    query: str
    coin_id: Optional[str] = None
    solana_address: Optional[str] = None
    network: str = "solana"
    mode: str = "public"  # pro | public | fixture
    basics: Section = field(default_factory=Section)
    security: Section = field(default_factory=Section)
    price_history: Section = field(default_factory=Section)
    liquidity: Section = field(default_factory=Section)
    holders: Section = field(default_factory=Section)
    comparables: Section = field(default_factory=Section)

    def gaps(self) -> list:
        out = []
        for name in ("basics", "security", "price_history", "liquidity", "holders", "comparables"):
            section = getattr(self, name)
            if section.gap:
                out.append(f"{name}: {section.gap}")
        return out


class DueDiligenceAgent:
    def __init__(self, client, network: str = "solana", days: int = 30, vs_currency: str = "usd"):
        self.client = client
        self.network = network
        self.days = days
        self.vs = vs_currency

    # ------------------------------------------------------------------
    def run(self, query: str) -> TokenDossier:
        dossier = TokenDossier(query=query, network=self.network, mode=getattr(self.client, "mode", "pro"))
        coin_payload = self._resolve(dossier, query)
        if coin_payload is not None:
            self._fill_basics(dossier, coin_payload)
            self._fill_price_history(dossier)
        if dossier.solana_address:
            self._fill_onchain(dossier)
        else:
            note = "No Solana contract address known for this token; onchain sections skipped."
            dossier.security.gap = note
            dossier.liquidity.gap = note
            dossier.holders.gap = note
        if dossier.coin_id:
            self._fill_comparables(dossier, coin_payload)
        return dossier

    # ------------------------------------------------------------------
    def _resolve(self, dossier: TokenDossier, query: str) -> Optional[dict]:
        """Resolve the user input to a CoinGecko coin payload.

        Accepts either a CoinGecko coin id ("jupiter-exchange-solana") or a
        Solana mint address ("JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN").
        """
        try:
            if looks_like_solana_address(query):
                dossier.solana_address = query
                result = self.client.coin_by_contract(self.network, query)
            else:
                result = self.client.coin(query)
        except CoinGeckoError as exc:
            dossier.basics.gap = f"Could not resolve token '{query}': {exc}"
            return None
        dossier.basics.sources.append(result)
        payload = result.data or {}
        dossier.coin_id = payload.get("id")
        # Discover the Solana mint address from the coin payload if needed.
        if not dossier.solana_address:
            platforms = payload.get("platforms") or {}
            addr = platforms.get(self.network)
            if addr:
                dossier.solana_address = addr
        return payload

    # ------------------------------------------------------------------
    def _fill_basics(self, dossier: TokenDossier, payload: dict) -> None:
        md = payload.get("market_data") or {}
        data = dossier.basics.data
        data["name"] = payload.get("name")
        data["symbol"] = (payload.get("symbol") or "").upper()
        data["coin_id"] = payload.get("id")
        data["categories"] = payload.get("categories") or []
        data["homepage"] = _first((payload.get("links") or {}).get("homepage"))
        data["current_price"] = _nested(md, "current_price", self.vs)
        data["market_cap"] = _nested(md, "market_cap", self.vs)
        data["fully_diluted_valuation"] = _nested(md, "fully_diluted_valuation", self.vs)
        data["total_volume_24h"] = _nested(md, "total_volume", self.vs)
        data["circulating_supply"] = md.get("circulating_supply")
        data["total_supply"] = md.get("total_supply")
        data["max_supply"] = md.get("max_supply")
        data["ath"] = _nested(md, "ath", self.vs)
        data["ath_date"] = (md.get("ath_date") or {}).get(self.vs)
        ath, price = data["ath"], data["current_price"]
        if ath and price:
            data["drawdown_from_ath_pct"] = (price / ath - 1.0) * 100.0
        circ, total = data["circulating_supply"], data["total_supply"]
        if circ and total:
            data["circulating_pct_of_total"] = circ / total * 100.0
        data["price_change_24h_pct"] = md.get("price_change_percentage_24h")
        data["market_cap_rank"] = payload.get("market_cap_rank")

    # ------------------------------------------------------------------
    def _fill_price_history(self, dossier: TokenDossier) -> None:
        section = dossier.price_history
        try:
            result = self.client.market_chart(dossier.coin_id, days=self.days, vs_currency=self.vs)
        except CoinGeckoError as exc:
            section.gap = f"Market chart unavailable: {exc}"
            return
        section.sources.append(result)
        prices = [p[1] for p in (result.data or {}).get("prices", []) if len(p) == 2]
        if len(prices) < 2:
            section.gap = "Market chart returned fewer than 2 price points."
            return
        data = section.data
        data["days"] = self.days
        data["points"] = len(prices)
        data["start_price"] = prices[0]
        data["end_price"] = prices[-1]
        data["change_pct"] = (prices[-1] / prices[0] - 1.0) * 100.0
        data["window_high"] = max(prices)
        data["window_low"] = min(prices)
        data["drawdown_from_window_high_pct"] = (prices[-1] / max(prices) - 1.0) * 100.0
        # Daily closes -> log returns -> volatility.
        daily = _daily_closes(result.data.get("prices", []))
        if len(daily) >= 3:
            returns = [math.log(daily[i] / daily[i - 1]) for i in range(1, len(daily)) if daily[i - 1] > 0]
            if len(returns) >= 2:
                daily_vol = statistics.pstdev(returns) * 100.0
                data["daily_volatility_pct"] = daily_vol
                data["annualized_volatility_pct"] = daily_vol * math.sqrt(365)

    # ------------------------------------------------------------------
    def _fill_onchain(self, dossier: TokenDossier) -> None:
        address = dossier.solana_address
        # --- token info: security flags + holder concentration ----------
        try:
            info = self.client.onchain_token_info(self.network, address)
            attrs = ((info.data or {}).get("data") or {}).get("attributes") or {}
            self._fill_security(dossier, attrs, info)
            self._fill_holders(dossier, attrs, info)
        except CoinGeckoError as exc:
            note = _onchain_gap_reason(exc, getattr(self.client, "mode", "pro"))
            dossier.security.gap = note
            dossier.holders.gap = note
        # --- pools: liquidity --------------------------------------------
        try:
            pools = self.client.onchain_token_pools(self.network, address)
            self._fill_liquidity(dossier, pools)
        except CoinGeckoError as exc:
            dossier.liquidity.gap = _onchain_gap_reason(exc, getattr(self.client, "mode", "pro"))

    def _fill_security(self, dossier: TokenDossier, attrs: dict, source: ApiResult) -> None:
        section = dossier.security
        section.sources.append(source)
        data = section.data
        data["gt_score"] = attrs.get("gt_score")
        data["gt_score_details"] = attrs.get("gt_score_details")
        # None means the authority was revoked / does not exist; a string
        # address means it is still active. Absent key = not reported.
        data["mint_authority"] = attrs.get("mint_authority", "__absent__")
        data["freeze_authority"] = attrs.get("freeze_authority", "__absent__")
        data["is_honeypot"] = attrs.get("is_honeypot")
        if not any(v not in (None, "__absent__") for v in data.values()):
            section.gap = "Token info endpoint returned no security fields for this token."

    def _fill_holders(self, dossier: TokenDossier, attrs: dict, source: ApiResult) -> None:
        section = dossier.holders
        holders = attrs.get("holders") or {}
        if not holders:
            section.gap = "Holder distribution not reported by the token info endpoint for this token."
            return
        section.sources.append(source)
        dist = holders.get("distribution_percentage") or {}
        section.data["holder_count"] = holders.get("count")
        section.data["top_10_pct"] = _as_float(dist.get("top_10"))
        section.data["top_25_pct"] = _as_float(dist.get("top_25"))
        section.data["top_50_pct"] = _as_float(dist.get("top_50"))
        section.data["others_pct"] = _as_float(dist.get("others"))

    def _fill_liquidity(self, dossier: TokenDossier, pools: ApiResult) -> None:
        section = dossier.liquidity
        section.sources.append(pools)
        included = {(inc.get("type"), inc.get("id")): inc for inc in (pools.data or {}).get("included", [])}
        rows = []
        total_reserve = 0.0
        total_volume = 0.0
        for pool in (pools.data or {}).get("data", []):
            attrs = pool.get("attributes") or {}
            reserve = _as_float(attrs.get("reserve_in_usd")) or 0.0
            volume = _as_float((attrs.get("volume_usd") or {}).get("h24")) or 0.0
            dex_id = ((pool.get("relationships") or {}).get("dex") or {}).get("data", {}).get("id")
            rows.append(
                {
                    "name": attrs.get("name"),
                    "dex": dex_id,
                    "reserve_usd": reserve,
                    "volume_24h_usd": volume,
                    "created_at": attrs.get("pool_created_at"),
                }
            )
            total_reserve += reserve
            total_volume += volume
        if not rows:
            section.gap = "No pools returned by the onchain pools endpoint for this token."
            return
        rows.sort(key=lambda r: r["reserve_usd"], reverse=True)
        data = section.data
        data["pools"] = rows[:10]
        data["pool_count_returned"] = len(rows)
        data["total_reserve_usd_top_pools"] = total_reserve
        data["total_volume_24h_usd_top_pools"] = total_volume
        if total_reserve > 0:
            data["largest_pool_share_pct"] = rows[0]["reserve_usd"] / total_reserve * 100.0

    # ------------------------------------------------------------------
    def _fill_comparables(self, dossier: TokenDossier, coin_payload: Optional[dict]) -> None:
        section = dossier.comparables
        categories = (coin_payload or {}).get("categories") or []
        if not categories:
            section.gap = "Coin has no categories on CoinGecko; no comparable set available."
            return
        try:
            cat_result = self.client.categories_list()
            id_by_name = {
                (c.get("name") or "").lower(): c.get("category_id") for c in cat_result.data or []
            }
            category_id = next(
                (id_by_name[c.lower()] for c in categories if c.lower() in id_by_name), None
            )
            if not category_id:
                section.gap = f"No category id matched {categories!r} in /coins/categories/list."
                return
            markets = self.client.markets_by_category(category_id)
        except CoinGeckoError as exc:
            section.gap = f"Comparable tokens unavailable: {exc}"
            return
        section.sources.extend([cat_result, markets])
        rows = []
        for coin in markets.data or []:
            if coin.get("id") == dossier.coin_id:
                continue
            rows.append(
                {
                    "name": coin.get("name"),
                    "symbol": (coin.get("symbol") or "").upper(),
                    "current_price": coin.get("current_price"),
                    "market_cap": coin.get("market_cap"),
                    "change_24h_pct": coin.get("price_change_percentage_24h"),
                    "change_30d_pct": coin.get("price_change_percentage_30d_in_currency"),
                }
            )
        section.data["category"] = category_id
        section.data["peers"] = rows[:5]
        if not rows:
            section.gap = "Category query returned no peer tokens."


# ----------------------------------------------------------------------
def _onchain_gap_reason(exc: CoinGeckoError, mode: str) -> str:
    if exc.status == 401 and mode == "public":
        return (
            "Onchain endpoints require a CoinGecko API key; in public (keyless) mode "
            "the API returned HTTP 401, so this data is unavailable in this run."
        )
    return f"Onchain request failed: {exc}"


def _nested(d: dict, key: str, currency: str):
    value = (d or {}).get(key)
    if isinstance(value, dict):
        return value.get(currency)
    return value


def _first(values):
    if isinstance(values, list):
        return next((v for v in values if v), None)
    return values


def _as_float(value) -> Optional[float]:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _daily_closes(prices: list) -> list:
    """Collapse a [timestamp_ms, price] series to one close per UTC day."""
    by_day: dict = {}
    for ts, price in prices:
        day = int(ts // 86_400_000)
        by_day[day] = price  # last write wins = that day's close
    return [by_day[d] for d in sorted(by_day)]
