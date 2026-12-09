#!/usr/bin/env python3
"""Record a fixture JSON for offline development/testing.

Fetches real responses for one token with the live CoinGecko client (Pro if
COINGECKO_API_KEY is set, otherwise public mode) and stores them under
``responses`` in the fixture file.

Onchain endpoints return HTTP 401 without a key. When that happens this
script stores a clearly-labelled SYNTHETIC sample built from the documented
CoinGecko Onchain API response schema instead, so the offline pipeline can
exercise the security/liquidity/holders renderers. Synthetic entries carry
``"_synthetic": true`` and the fixture client marks them in every brief.

Usage:
    python scripts/record_fixture.py [coin_id] [solana_address] [outfile]
Defaults: jupiter-exchange-solana / JUP mint / fixtures/jup_fixture.json
"""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agent.coingecko_client import CoinGeckoClient, CoinGeckoError  # noqa: E402

COIN_ID = sys.argv[1] if len(sys.argv) > 1 else "jupiter-exchange-solana"
ADDRESS = sys.argv[2] if len(sys.argv) > 2 else "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN"
OUT = Path(sys.argv[3]) if len(sys.argv) > 3 else Path("fixtures/jup_fixture.json")


def capture(fn):
    try:
        result = fn()
        return {"data": result.data, "url": result.url, "retrieved_at": result.retrieved_at}
    except CoinGeckoError as exc:
        return {"data": None, "error": str(exc), "status": exc.status}


def synthetic_onchain_info(address: str) -> dict:
    return {
        "_synthetic": True,
        "_note": (
            "SYNTHETIC sample built from the documented CoinGecko Onchain API "
            "response schema. Values are illustrative, NOT live data for this "
            "token. Re-record with a Pro API key to replace with real data."
        ),
        "data": {
            "data": {
                "id": f"solana_{address}",
                "type": "token_info",
                "attributes": {
                    "name": "Sample Token",
                    "symbol": "SMPL",
                    "gt_score": 68.5,
                    "gt_score_details": {
                        "creation": 80.0,
                        "pool": 62.0,
                        "holders": 74.0,
                        "market": 65.0,
                        "security": 70.0,
                    },
                    "holders": {
                        "count": 812345,
                        "distribution_percentage": {
                            "top_10": "21.35",
                            "top_25": "32.10",
                            "top_50": "41.87",
                            "others": "58.13",
                        },
                    },
                    "mint_authority": None,
                    "freeze_authority": "FreezeAuthority111111111111111111111111111",
                    "is_honeypot": False,
                },
            }
        },
        "url": "fixture://onchain_token_info",
        "retrieved_at": "synthetic",
    }


def synthetic_onchain_pools(address: str) -> dict:
    return {
        "_synthetic": True,
        "_note": (
            "SYNTHETIC sample built from the documented CoinGecko Onchain API "
            "response schema. Values are illustrative, NOT live data for this "
            "token. Re-record with a Pro API key to replace with real data."
        ),
        "data": {
            "data": [
                {
                    "id": f"solana_POOLADDRESS1{address[:6]}",
                    "type": "pool",
                    "attributes": {
                        "name": "SMPL / SOL",
                        "reserve_in_usd": "15234567.89",
                        "volume_usd": {"h24": "3456789.01"},
                        "pool_created_at": "2024-01-15T00:00:00Z",
                    },
                    "relationships": {"dex": {"data": {"id": "raydium", "type": "dex"}}},
                },
                {
                    "id": f"solana_POOLADDRESS2{address[:6]}",
                    "type": "pool",
                    "attributes": {
                        "name": "SMPL / USDC",
                        "reserve_in_usd": "8234567.89",
                        "volume_usd": {"h24": "1234567.89"},
                        "pool_created_at": "2024-02-01T00:00:00Z",
                    },
                    "relationships": {"dex": {"data": {"id": "orca", "type": "dex"}}},
                },
            ],
            "included": [],
        },
        "url": "fixture://onchain_token_pools",
        "retrieved_at": "synthetic",
    }


def main() -> int:
    client = CoinGeckoClient(api_key=os.environ.get("COINGECKO_API_KEY") or None)
    responses = {}
    responses["coin"] = capture(lambda: client.coin(COIN_ID))
    responses["coin_by_contract"] = capture(lambda: client.coin_by_contract("solana", ADDRESS))
    responses["market_chart"] = capture(lambda: client.market_chart(COIN_ID, days=30))
    responses["categories_list"] = capture(lambda: client.categories_list())

    # Record markets for the coin's first category that has an id match.
    coin_data = (responses["coin"].get("data") or {})
    categories = coin_data.get("categories") or []
    cat_list = responses["categories_list"].get("data") or []
    id_by_name = {(c.get("name") or "").lower(): c.get("category_id") for c in cat_list}
    by_category = {}
    for name in categories:
        cid = id_by_name.get(name.lower())
        if cid:
            entry = capture(lambda cid=cid: client.markets_by_category(cid))
            if entry.get("data"):
                by_category[cid] = entry["data"]
            break
    responses["markets_by_category"] = {
        "data": by_category.get(next(iter(by_category), ""), []),
        "by_category": by_category,
        "url": "fixture://markets_by_category",
        "retrieved_at": "recorded",
    }

    responses["onchain_token"] = capture(lambda: client.onchain_token("solana", ADDRESS))
    responses["onchain_token_info"] = capture(lambda: client.onchain_token_info("solana", ADDRESS))
    responses["onchain_token_pools"] = capture(lambda: client.onchain_token_pools("solana", ADDRESS))
    if responses["onchain_token_info"].get("data") is None:
        err = responses["onchain_token_info"].get("error", "")
        responses["onchain_token_info"] = synthetic_onchain_info(ADDRESS)
        responses["onchain_token_info"]["_live_error"] = err
    if responses["onchain_token_pools"].get("data") is None:
        err = responses["onchain_token_pools"].get("error", "")
        responses["onchain_token_pools"] = synthetic_onchain_pools(ADDRESS)
        responses["onchain_token_pools"]["_live_error"] = err

    fixture = {
        "meta": {
            "description": "Recorded CoinGecko responses for offline pipeline tests.",
            "coin_id": COIN_ID,
            "solana_address": ADDRESS,
            "mode_at_record_time": client.mode,
            "warning": "Entries with _synthetic=true are documented-schema samples, not live data.",
        },
        "responses": responses,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(fixture, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Wrote {OUT} ({OUT.stat().st_size:,} bytes)")
    for key, entry in responses.items():
        state = "synthetic" if entry.get("_synthetic") else ("ok" if entry.get("data") is not None else f"ERROR: {entry.get('error')}")
        print(f"  {key}: {state}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
