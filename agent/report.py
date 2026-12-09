"""Render a TokenDossier as a Markdown due-diligence brief.

Rules enforced here:
- Every section ends with a ``Source:`` line naming the exact CoinGecko
  endpoint(s) and URL(s) the numbers came from.
- The risk summary only restates facts present in the data (with the
  numbers). It never gives investment advice or a buy/sell view.
- Missing data is shown as a "Data gap" note, never silently dropped.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from .agent import TokenDossier

MODE_LABELS = {
    "pro": "CoinGecko Pro API (API key)",
    "public": "CoinGecko Public API (no key -- degraded mode)",
    "fixture": "Offline fixture data (recorded/sample responses)",
}


def render(dossier: TokenDossier) -> str:
    basics = dossier.basics.data
    name = basics.get("name") or dossier.query
    symbol = basics.get("symbol") or "?"
    lines: list[str] = []
    lines.append(f"# Token Due Diligence Brief -- {name} ({symbol})")
    lines.append("")
    lines.append(f"- **Query:** `{dossier.query}`")
    if dossier.coin_id:
        lines.append(f"- **CoinGecko coin id:** `{dossier.coin_id}`")
    if dossier.solana_address:
        lines.append(f"- **Solana mint address:** `{dossier.solana_address}`")
    lines.append(f"- **Generated:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    lines.append(f"- **Data mode:** {MODE_LABELS.get(dossier.mode, dossier.mode)}")
    lines.append("")
    lines.append(
        "> Auto-generated from CoinGecko API data. Figures are only as current as the "
        "timestamps in the Source lines. This brief states data facts only -- it is "
        "**not investment advice**."
    )
    lines.append("")

    _section_basics(lines, dossier)
    _section_security(lines, dossier)
    _section_price_history(lines, dossier)
    _section_liquidity(lines, dossier)
    _section_holders(lines, dossier)
    _section_comparables(lines, dossier)
    _section_risks(lines, dossier)
    _section_gaps(lines, dossier)
    return "\n".join(lines).rstrip() + "\n"


# ----------------------------------------------------------------------
def _section_basics(lines: list, dossier: TokenDossier) -> None:
    s = dossier.basics
    lines.append("## 1. Token Basics & Market Snapshot")
    lines.append("")
    if s.gap:
        lines.append(f"_Data gap: {s.gap}_")
        lines.append("")
        return
    d = s.data
    rows = [
        ("Name", d.get("name")),
        ("Symbol", d.get("symbol")),
        ("Market cap rank", _fmt_int(d.get("market_cap_rank"))),
        ("Current price", _fmt_usd(d.get("current_price"))),
        ("Market cap", _fmt_usd(d.get("market_cap"))),
        ("Fully diluted valuation", _fmt_usd(d.get("fully_diluted_valuation"))),
        ("24h trading volume (all markets)", _fmt_usd(d.get("total_volume_24h"))),
        ("24h price change", _fmt_pct(d.get("price_change_24h_pct"))),
        ("Circulating supply", _fmt_num(d.get("circulating_supply"))),
        ("Total supply", _fmt_num(d.get("total_supply"))),
        ("Max supply", _fmt_num(d.get("max_supply"))),
        ("Circulating / total supply", _fmt_share(d.get("circulating_pct_of_total"))),
        ("All-time high", _fmt_usd(d.get("ath"))),
        ("Drawdown from ATH", _fmt_pct(d.get("drawdown_from_ath_pct"))),
        ("Categories", ", ".join(d.get("categories") or []) or None),
        ("Homepage", d.get("homepage")),
    ]
    lines.extend(_table(rows))
    _sources(lines, s.sources)


def _section_security(lines: list, dossier: TokenDossier) -> None:
    s = dossier.security
    lines.append("## 2. Security Flags (Solana Onchain)")
    lines.append("")
    if s.gap:
        lines.append(f"_Data gap: {s.gap}_")
        lines.append("")
        return
    d = s.data
    rows = [
        ("GT Score (GeckoTerminal security score)", _fmt_num(d.get("gt_score"))),
        ("Mint authority", _authority_label(d.get("mint_authority"))),
        ("Freeze authority", _authority_label(d.get("freeze_authority"))),
        ("Honeypot flag", _fmt_bool(d.get("is_honeypot"))),
    ]
    lines.extend(_table(rows))
    details = d.get("gt_score_details")
    if isinstance(details, dict) and details:
        lines.append("GT Score detail components:")
        lines.append("")
        for key, value in details.items():
            lines.append(f"- {key}: {value}")
        lines.append("")
    _sources(lines, s.sources)


def _section_price_history(lines: list, dossier: TokenDossier) -> None:
    s = dossier.price_history
    lines.append(f"## 3. Price History ({s.data.get('days', 30)}d)")
    lines.append("")
    if s.gap:
        lines.append(f"_Data gap: {s.gap}_")
        lines.append("")
        return
    d = s.data
    rows = [
        ("Window start price", _fmt_usd(d.get("start_price"))),
        ("Window end price", _fmt_usd(d.get("end_price"))),
        (f"Change over {d.get('days')}d", _fmt_pct(d.get("change_pct"))),
        ("Window high", _fmt_usd(d.get("window_high"))),
        ("Window low", _fmt_usd(d.get("window_low"))),
        ("Drawdown from window high", _fmt_pct(d.get("drawdown_from_window_high_pct"))),
        ("Daily volatility (log returns)", _fmt_share(d.get("daily_volatility_pct"))),
        ("Annualized volatility", _fmt_share(d.get("annualized_volatility_pct"))),
        ("Data points", _fmt_int(d.get("points"))),
    ]
    lines.extend(_table(rows))
    _sources(lines, s.sources)


def _section_liquidity(lines: list, dossier: TokenDossier) -> None:
    s = dossier.liquidity
    lines.append("## 4. Onchain Liquidity (Solana DEX Pools)")
    lines.append("")
    if s.gap:
        lines.append(f"_Data gap: {s.gap}_")
        lines.append("")
        return
    d = s.data
    rows = [
        ("Pools returned (top by 24h volume)", _fmt_int(d.get("pool_count_returned"))),
        ("Total reserve, returned pools", _fmt_usd(d.get("total_reserve_usd_top_pools"))),
        ("Total 24h volume, returned pools", _fmt_usd(d.get("total_volume_24h_usd_top_pools"))),
        ("Largest pool share of tracked reserve", _fmt_share(d.get("largest_pool_share_pct"))),
    ]
    lines.extend(_table(rows))
    pools = d.get("pools") or []
    if pools:
        lines.append("| Pool | DEX | Reserve (USD) | 24h volume (USD) |")
        lines.append("|---|---|---:|---:|")
        for pool in pools:
            lines.append(
                f"| {pool.get('name') or '-'} | {pool.get('dex') or '-'} | "
                f"{_fmt_usd(pool.get('reserve_usd'))} | {_fmt_usd(pool.get('volume_24h_usd'))} |"
            )
        lines.append("")
    _sources(lines, s.sources)


def _section_holders(lines: list, dossier: TokenDossier) -> None:
    s = dossier.holders
    lines.append("## 5. Holder Concentration")
    lines.append("")
    if s.gap:
        lines.append(f"_Data gap: {s.gap}_")
        lines.append("")
        return
    d = s.data
    rows = [
        ("Holder count", _fmt_int(d.get("holder_count"))),
        ("Top 10 holders", _fmt_share(d.get("top_10_pct"))),
        ("Top 25 holders", _fmt_share(d.get("top_25_pct"))),
        ("Top 50 holders", _fmt_share(d.get("top_50_pct"))),
        ("All other holders", _fmt_share(d.get("others_pct"))),
    ]
    lines.extend(_table(rows))
    _sources(lines, s.sources)


def _section_comparables(lines: list, dossier: TokenDossier) -> None:
    s = dossier.comparables
    lines.append("## 6. Comparable Tokens (Same CoinGecko Category)")
    lines.append("")
    if s.gap:
        lines.append(f"_Data gap: {s.gap}_")
        lines.append("")
        return
    peers = s.data.get("peers") or []
    lines.append(f"Category: `{s.data.get('category')}` -- largest peers by market cap:")
    lines.append("")
    lines.append("| Token | Price | Market cap | 24h % | 30d % |")
    lines.append("|---|---:|---:|---:|---:|")
    for peer in peers:
        lines.append(
            f"| {peer.get('name')} ({peer.get('symbol')}) | {_fmt_usd(peer.get('current_price'))} | "
            f"{_fmt_usd(peer.get('market_cap'))} | {_fmt_pct(peer.get('change_24h_pct'))} | "
            f"{_fmt_pct(peer.get('change_30d_pct'))} |"
        )
    lines.append("")
    _sources(lines, s.sources)


def _section_risks(lines: list, dossier: TokenDossier) -> None:
    lines.append("## 7. Risk Facts (Data Only -- No Investment Advice)")
    lines.append("")
    facts = risk_facts(dossier)
    if facts:
        for fact in facts:
            lines.append(f"- {fact}")
    else:
        lines.append("- No risk facts could be derived; see the data gaps below.")
    lines.append("")


def _section_gaps(lines: list, dossier: TokenDossier) -> None:
    gaps = dossier.gaps()
    lines.append("## 8. Data Gaps & Limitations")
    lines.append("")
    if gaps:
        for gap in gaps:
            lines.append(f"- {gap}")
    else:
        lines.append("- No section is missing.")
    # Honesty check: if any cited source is a synthetic fixture sample,
    # say so here as well (it is also marked on each Source line).
    synthetic = []
    for name in ("security", "liquidity", "holders", "basics", "price_history", "comparables"):
        for src in getattr(dossier, name).sources:
            if "SYNTHETIC SAMPLE" in (src.url or ""):
                synthetic.append(name)
    if synthetic:
        lines.append(
            "- Sections populated from SYNTHETIC fixture samples (documented response "
            f"schema, not live data): {', '.join(sorted(set(synthetic)))}. Re-run with a "
            "CoinGecko Pro API key to replace them with live onchain data."
        )
    lines.append("")
    lines.append(
        "_Liquidity figures cover only the pools returned by the pools endpoint "
        "(top pools by 24h volume), not every pool in existence. Holder distribution "
        "is reported by the token info endpoint and may lag real-time balances._"
    )
    lines.append("")


# ----------------------------------------------------------------------
def risk_facts(dossier: TokenDossier) -> list:
    """Derive factual risk statements strictly from gathered data."""
    facts: list[str] = []
    sec = dossier.security.data
    if sec:
        mint = sec.get("mint_authority")
        if isinstance(mint, str) and mint not in ("__absent__",):
            facts.append(
                f"Mint authority is still active (`{mint}`): new tokens can still be minted."
            )
        elif mint is None:
            facts.append("Mint authority is revoked / absent: the token supply cannot be inflated by the mint authority.")
        freeze = sec.get("freeze_authority")
        if isinstance(freeze, str) and freeze not in ("__absent__",):
            facts.append(
                f"Freeze authority is still active (`{freeze}`): token accounts can be frozen by the authority."
            )
        elif freeze is None:
            facts.append("Freeze authority is revoked / absent: holders' accounts cannot be frozen by an authority.")
        if sec.get("gt_score") is not None:
            facts.append(f"GeckoTerminal GT Score for this token is {sec['gt_score']} (0-100 scale).")
        if sec.get("is_honeypot") is True:
            facts.append("The token info endpoint flags this token as a honeypot.")
    holders = dossier.holders.data
    if holders.get("top_10_pct") is not None:
        facts.append(
            f"Top 10 holders control {_fmt_share(holders['top_10_pct'])} of the supply "
            f"across {holders.get('holder_count')} holders."
        )
    liq = dossier.liquidity.data
    if liq.get("largest_pool_share_pct") is not None:
        facts.append(
            f"Liquidity is concentrated: the largest pool holds "
            f"{_fmt_share(liq['largest_pool_share_pct'])} of the "
            f"{_fmt_usd(liq.get('total_reserve_usd_top_pools'))} reserve tracked across returned pools."
        )
    basics = dossier.basics.data
    if basics.get("drawdown_from_ath_pct") is not None:
        facts.append(
            f"Price is {_fmt_share(abs(basics['drawdown_from_ath_pct']))} below its all-time high of "
            f"{_fmt_usd(basics.get('ath'))}."
        )
    if basics.get("circulating_pct_of_total") is not None:
        facts.append(
            f"Circulating supply is {_fmt_share(basics['circulating_pct_of_total'])} of total supply; "
            "the remainder is not yet in circulation."
        )
    hist = dossier.price_history.data
    if hist.get("daily_volatility_pct") is not None:
        facts.append(
            f"Realized daily volatility over the last {hist.get('days')} days is "
            f"{_fmt_share(hist['daily_volatility_pct'])} (annualized {_fmt_share(hist.get('annualized_volatility_pct'))})."
        )
    return facts


# ----------------------------------------------------------------------
def _table(rows) -> list:
    out = ["| Metric | Value |", "|---|---|"]
    for label, value in rows:
        if value is None or value == "":
            value = "n/a"
        out.append(f"| {label} | {value} |")
    out.append("")
    return out


def _sources(lines: list, sources) -> None:
    for src in sources:
        lines.append(f"> Source: `{src.endpoint}` -- {src.url} (retrieved {src.retrieved_at} UTC)")
    if sources:
        lines.append("")


def _fmt_usd(value) -> Optional[str]:
    if value is None:
        return None
    try:
        v = float(value)
    except (TypeError, ValueError):
        return str(value)
    if v != 0 and abs(v) < 0.01:
        return f"${v:,.6f}"
    return f"${v:,.2f}"


def _fmt_pct(value) -> Optional[str]:
    if value is None:
        return None
    try:
        return f"{float(value):+.2f}%"
    except (TypeError, ValueError):
        return str(value)


def _fmt_share(value) -> Optional[str]:
    """Percentage share (no forced + sign, unlike price changes)."""
    if value is None:
        return None
    try:
        return f"{float(value):.2f}%"
    except (TypeError, ValueError):
        return str(value)


def _fmt_num(value) -> Optional[str]:
    if value is None:
        return None
    try:
        return f"{float(value):,.2f}"
    except (TypeError, ValueError):
        return str(value)


def _fmt_int(value) -> Optional[str]:
    if value is None:
        return None
    try:
        return f"{int(value):,}"
    except (TypeError, ValueError):
        return str(value)


def _fmt_bool(value) -> Optional[str]:
    if value is None:
        return None
    return "yes" if value else "no"


def _authority_label(value) -> Optional[str]:
    if value == "__absent__":
        return None  # rendered as n/a -> "not reported"
    if value is None:
        return "revoked / none"
    return f"active ({value})"
