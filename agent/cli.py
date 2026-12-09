"""Command line entry point.

Usage:
    python -m agent <token> [--days 30] [--network solana] [--out brief.md]
    python -m agent --fixture fixtures/jup_fixture.json JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN

``<token>`` is either a CoinGecko coin id (e.g. ``jupiter-exchange-solana``,
``solana``) or a Solana mint address.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .agent import DueDiligenceAgent
from .coingecko_client import CoinGeckoClient
from .fixture_client import FixtureClient
from .report import render


def _load_dotenv() -> None:
    """Minimal .env loader: KEY=VALUE lines, never overrides real env vars."""
    env_path = Path.cwd() / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def build_client(args) -> object:
    if args.fixture:
        return FixtureClient(args.fixture)
    api_key = os.environ.get("COINGECKO_API_KEY") or None
    min_interval = os.environ.get("COINGECKO_MIN_INTERVAL")
    client = CoinGeckoClient(api_key=api_key)
    if min_interval:
        try:
            client.min_interval = float(min_interval)
        except ValueError:
            pass
    if not api_key:
        print(
            "[agent] No COINGECKO_API_KEY set -- running in public degraded mode. "
            "Coin data will load, but Solana onchain sections (security flags, "
            "liquidity, holders) require a key and will be reported as data gaps.",
            file=sys.stderr,
        )
    else:
        # Safe diagnostics only: never print the key itself, just its shape,
        # so CI logs can distinguish "key not injected" from "key malformed".
        print(
            "[agent] Key check: present=yes "
            f"length={len(api_key)} "
            f"starts_cg={api_key.startswith('CG-')} "
            f"has_whitespace={any(ch.isspace() for ch in api_key)} "
            f"mode={client.mode}",
            file=sys.stderr,
        )
    return client


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="agent",
        description="Generate a sourced due-diligence brief for a token using the CoinGecko API.",
    )
    parser.add_argument("token", help="CoinGecko coin id (e.g. solana) or Solana mint address")
    parser.add_argument("--days", type=int, default=30, help="price history window in days (default 30)")
    parser.add_argument("--network", default="solana", help="onchain network slug (default solana)")
    parser.add_argument("--vs", default="usd", help="quote currency (default usd)")
    parser.add_argument("--out", help="write the brief to this file instead of stdout")
    parser.add_argument("--fixture", help="offline mode: read recorded responses from this fixture JSON")
    args = parser.parse_args(argv)

    _load_dotenv()
    client = build_client(args)
    agent = DueDiligenceAgent(client, network=args.network, days=args.days, vs_currency=args.vs)
    dossier = agent.run(args.token)
    brief = render(dossier)

    if args.out:
        Path(args.out).write_text(brief, encoding="utf-8")
        print(f"[agent] Brief written to {args.out}", file=sys.stderr)
    else:
        print(brief)
    if dossier.basics.gap:
        print(f"[agent] WARNING: {dossier.basics.gap}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
