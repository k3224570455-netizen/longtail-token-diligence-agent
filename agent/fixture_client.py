"""Offline fixture client: same surface as CoinGeckoClient, but answers
from a recorded JSON fixture instead of the network.

Used to (a) develop/test the brief pipeline without burning API quota and
(b) prove the pipeline end-to-end before a Pro API key is available.
Sections with no recorded response raise CoinGeckoError, so the agent's
data-gap handling is exercised exactly as in live mode.
"""

from __future__ import annotations

import json
from pathlib import Path

from .coingecko_client import ApiResult, CoinGeckoError


class FixtureClient:
    mode = "fixture"

    def __init__(self, fixture_path: str):
        raw = json.loads(Path(fixture_path).read_text(encoding="utf-8"))
        self._sections = raw.get("responses", raw)
        self.meta = raw.get("meta", {})

    def _result(self, key: str, endpoint: str) -> ApiResult:
        entry = self._sections.get(key)
        if not entry or entry.get("data") is None:
            note = (entry or {}).get("error") or "no recorded response in fixture"
            raise CoinGeckoError(f"Fixture miss for {key}: {note}")
        url = entry.get("url", f"fixture://{key}")
        if entry.get("_synthetic"):
            # Transparency: schema-based samples must be labelled as such
            # everywhere they surface, including inside generated briefs.
            url += " (SYNTHETIC SAMPLE -- documented response schema, not live data)"
        return ApiResult(
            data=entry["data"],
            endpoint=endpoint,
            url=url,
            retrieved_at=entry.get("retrieved_at", "fixture"),
        )

    # Coin endpoints ------------------------------------------------------
    def coin(self, coin_id: str) -> ApiResult:
        return self._result("coin", "GET /coins/{id}")

    def coin_by_contract(self, platform_id: str, contract_address: str) -> ApiResult:
        return self._result("coin_by_contract", "GET /coins/{platform_id}/contract/{contract_address}")

    def market_chart(self, coin_id: str, days: int = 30, vs_currency: str = "usd") -> ApiResult:
        return self._result("market_chart", "GET /coins/{id}/market_chart")

    def categories_list(self) -> ApiResult:
        return self._result("categories_list", "GET /coins/categories/list")

    def markets_by_category(self, category_id: str, vs_currency: str = "usd", per_page: int = 6) -> ApiResult:
        entry = self._sections.get("markets_by_category") or {}
        recorded = entry.get("by_category", {})
        if category_id in recorded:
            return ApiResult(
                data=recorded[category_id],
                endpoint="GET /coins/markets?category={category_id}",
                url=entry.get("url", "fixture://markets_by_category"),
                retrieved_at=entry.get("retrieved_at", "fixture"),
            )
        return self._result("markets_by_category", "GET /coins/markets?category={category_id}")

    # Onchain endpoints -----------------------------------------------------
    def onchain_token(self, network: str, token_address: str) -> ApiResult:
        return self._result("onchain_token", "GET /onchain/networks/{network}/tokens/{address}")

    def onchain_token_info(self, network: str, token_address: str) -> ApiResult:
        return self._result("onchain_token_info", "GET /onchain/networks/{network}/tokens/{address}/info")

    def onchain_token_pools(self, network: str, token_address: str) -> ApiResult:
        return self._result("onchain_token_pools", "GET /onchain/networks/{network}/tokens/{address}/pools")
