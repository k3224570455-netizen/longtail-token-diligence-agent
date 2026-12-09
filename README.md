# Token Due Diligence Agent

An AI-agent-style research tool built for the **Superteam Earn "Long Tail"
hackathon -- AI Agents track (CoinGecko data)**. Give it a token -- a Solana
mint address or a CoinGecko coin id -- and it automatically gathers market,
security, liquidity and holder data from the CoinGecko API and produces a
**fully sourced Markdown due-diligence brief**: every figure cites the exact
API endpoint it came from, and a final section lists factual risk points
(data only, never investment advice).

## What it does

For one token, the agent:

1. **Resolves the input** -- a Solana mint address is resolved through
   `/coins/solana/contract/{address}`; a coin id through `/coins/{id}`.
2. **Token basics & market snapshot** -- price, market cap, FDV, 24h volume,
   supply (circulating / total / max), ATH and drawdown from ATH, categories.
3. **Security flags (Solana onchain)** -- GT Score, whether the **mint
   authority** and **freeze authority** are still active or revoked,
   honeypot flag.
4. **Price history** -- 30 days of market-chart data: change %, window
   high/low, drawdown from window high, realized daily & annualized
   volatility from daily log returns.
5. **Onchain liquidity** -- top Solana DEX pools (Raydium, Orca, ...):
   reserve per pool, 24h volume, total tracked reserve, largest-pool share.
6. **Holder concentration** -- holder count and the share of supply held by
   the top 10 / 25 / 50 holders.
7. **Comparable tokens** -- the largest peers in the token's primary
   CoinGecko category.
8. **Risk facts** -- statements derived strictly from the numbers above
   (e.g. "mint authority is still active", "top 10 holders control X%").
   Missing data is reported as an explicit **data gap**, never invented.

## Quick start

### Requirements

- Python 3.10+ (standard library only -- **zero third-party dependencies**)

### Install

```bash
git clone <this-repo-url> longtail-agent
cd longtail-agent
# nothing to pip-install; optionally create a venv anyway:
python3 -m venv .venv && source .venv/bin/activate
```

### Configure

```bash
cp .env.example .env
# edit .env and set:
# COINGECKO_API_KEY=<your CoinGecko Pro / Analyst plan key>
```

The key can also be exported directly (`export COINGECKO_API_KEY=...`).
See [Degraded mode](#degraded-mode-no-api-key) for what happens without one.

### Run

```bash
# by Solana mint address (JUP):
python -m agent JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN

# by CoinGecko coin id, writing to a file:
python -m agent jupiter-exchange-solana --out brief.md

# options:
python -m agent solana --days 90            # longer price-history window
python -m agent <token> --network solana    # onchain network (default: solana)

# offline mode (recorded/sample responses, no network, no key needed):
python -m agent --fixture fixtures/jup_fixture.json JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN
```

### Sample output

Full generated briefs are in [`examples/`](examples/):

- [`examples/jupiter_due_diligence_live.md`](examples/jupiter_due_diligence_live.md) --
  live run against the public API (degraded mode: onchain sections shown as
  data gaps).
- [`examples/jupiter_due_diligence_fixture.md`](examples/jupiter_due_diligence_fixture.md) --
  offline fixture run; coin data is recorded live data, onchain sections use
  clearly-labelled synthetic samples (see fixture notes) because those
  endpoints require a key.

Terminal run (public degraded mode):

```text
$ python -m agent JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN --out brief.md
[agent] No COINGECKO_API_KEY set -- running in public degraded mode. ...
[agent] Brief written to brief.md
```

Excerpt of the generated brief:

```markdown
## 1. Token Basics & Market Snapshot
| Metric | Value |
|---|---|
| Name | Jupiter |
| Current price | $0.20 |
| Market cap | $651,647,968.00 |
| Drawdown from ATH | -90.18% |
> Source: `GET /coins/{platform_id}/contract/{contract_address}` -- https://...
```

## Screenshots

![Agent overview](docs/demo-overview.png)

![Live GitHub Actions run producing the JUP brief](docs/demo-run.png)

![How the CoinGecko Pro API drives each section](docs/demo-api.png)

The full generated briefs are in [`examples/`](examples/) — every number carries a `Source:` line. A live brief produced by GitHub Actions with a real CoinGecko Pro API key is [`examples/actions_JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN.md`](examples/actions_JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN.md).

## How CoinGecko API is used

Base URL with a key: `https://pro-api.coingecko.com/api/v3`, authenticated
with the `x-cg-pro-api-key` request header (key read from the
`COINGECKO_API_KEY` environment variable -- never hard-coded, never
committed; see `.env.example`). Without a key the client falls back to
`https://api.coingecko.com/api/v3`. The client
(`agent/coingecko_client.py`) applies a minimum interval between calls
(0.5s with a key, 3.0s without) and retries HTTP 429/5xx with exponential
backoff, honouring `Retry-After`.

| Endpoint | Used for |
|---|---|
| `GET /coins/{id}` | Resolve a coin id; basics & market snapshot |
| `GET /coins/{platform_id}/contract/{contract_address}` | Resolve a Solana mint address to a coin |
| `GET /coins/{id}/market_chart` | 30d price history -> change, drawdown, volatility |
| `GET /onchain/networks/solana/tokens/{address}/info` | Security flags (GT Score, mint/freeze authority) + holder distribution |
| `GET /onchain/networks/solana/tokens/{address}/pools` | DEX liquidity: reserves, 24h volume, pool concentration |
| `GET /onchain/networks/solana/tokens/{address}` | Onchain token snapshot (available in client) |
| `GET /coins/categories/list` + `GET /coins/markets?category=...` | Comparable tokens in the same category |

Every number in the brief is followed by a `Source:` line naming the
endpoint and the full URL actually requested, with the retrieval timestamp.

## How Solana is used

Solana is the agent's onchain data layer, accessed entirely through
CoinGecko's Onchain API with `network=solana`:

- **Mint address as a first-class input.** A user can paste any Solana SPL
  token mint address; the agent resolves it to the CoinGecko coin via
  `/coins/solana/contract/{address}` and discovers the mint address from a
  coin id via the coin's `platforms.solana` field.
- **Solana-specific security model.** SPL tokens have two authority risks
  that EVM tokens don't express the same way: an active **mint authority**
  (supply can still be inflated) and an active **freeze authority** (holder
  accounts can be frozen). The agent reads both from the onchain token-info
  endpoint and states them as explicit risk facts.
- **Solana DEX liquidity.** Reserves and 24h volume are aggregated from the
  token's Solana DEX pools (Raydium, Orca, Meteora, ...) via the onchain
  pools endpoint, including how concentrated liquidity is in the largest
  pool.
- **Holder distribution on Solana** (top-10/25/50 share and holder count)
  comes from the same onchain token-info response.

## Degraded mode (no API key)

The Onchain endpoints require an API key (they return HTTP 401 without
one). Without `COINGECKO_API_KEY` the agent still runs end-to-end on the
public API: basics, price history and comparables are fully populated, and
the security / liquidity / holders sections are rendered as explicit
**data gaps** explaining why. With the hackathon Analyst-plan key, all
sections populate from live data.

## Project layout

```text
agent/
  coingecko_client.py  Pro/public client: auth header, rate limit, retries
  agent.py             Orchestration: resolve -> gather -> compute stats
  report.py            Markdown brief renderer + factual risk summary
  fixture_client.py    Offline client backed by recorded responses
  cli.py               `python -m agent <token>` entry point
fixtures/jup_fixture.json   Recorded JUP responses (+ labelled synthetic onchain samples)
scripts/record_fixture.py   Re-record a fixture from the live API
tests/test_offline_fixture.py  Offline end-to-end smoke test (11 checks)
examples/                   Generated sample briefs (live + fixture)
```

## Testing

```bash
python tests/test_offline_fixture.py   # offline, no key, no network
python -m agent solana                 # live smoke test
```

## Disclaimer

The brief is auto-generated from CoinGecko API data for research purposes.
It states data facts and their sources only; it is **not investment
advice** and makes no recommendation about any token.
