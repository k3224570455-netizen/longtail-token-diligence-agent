# Token Due Diligence Brief -- Jupiter (JUP)

- **Query:** `JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN`
- **CoinGecko coin id:** `jupiter-exchange-solana`
- **Solana mint address:** `JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN`
- **Generated:** 2026-12-09 04:15 UTC
- **Data mode:** Offline fixture data (recorded/sample responses)

> Auto-generated from CoinGecko API data. Figures are only as current as the timestamps in the Source lines. This brief states data facts only -- it is **not investment advice**.

## 1. Token Basics & Market Snapshot

| Metric | Value |
|---|---|
| Name | Jupiter |
| Symbol | JUP |
| Market cap rank | 81 |
| Current price | $0.20 |
| Market cap | $651,647,968.00 |
| Fully diluted valuation | $1,347,024,927.00 |
| 24h trading volume (all markets) | $33,943,152.00 |
| 24h price change | -2.12% |
| Circulating supply | 3,319,369,204.37 |
| Total supply | 6,861,485,464.56 |
| Max supply | 10,000,000,000.00 |
| Circulating / total supply | 48.38% |
| All-time high | $2.00 |
| Drawdown from ATH | -90.18% |
| Categories | Decentralized Exchange (DEX), Exchange-based Tokens, Decentralized Finance (DeFi), Perpetuals, Solana Ecosystem, Launchpad, GMCI DeFi Index, Dex Aggregator, GMCI Index, Made in USA, Unichain Ecosystem |
| Homepage | n/a |

> Source: `GET /coins/{platform_id}/contract/{contract_address}` -- https://api.coingecko.com/api/v3/coins/solana/contract/JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN?localization=false&tickers=false&market_data=true&community_data=false&developer_data=false (retrieved 2026-12-09T04:14:11Z UTC)

## 2. Security Flags (Solana Onchain)

| Metric | Value |
|---|---|
| GT Score (GeckoTerminal security score) | 68.50 |
| Mint authority | revoked / none |
| Freeze authority | active (FreezeAuthority111111111111111111111111111) |
| Honeypot flag | no |

GT Score detail components:

- creation: 80.0
- pool: 62.0
- holders: 74.0
- market: 65.0
- security: 70.0

> Source: `GET /onchain/networks/{network}/tokens/{address}/info` -- fixture://onchain_token_info (SYNTHETIC SAMPLE -- documented response schema, not live data) (retrieved synthetic UTC)

## 3. Price History (30d)

| Metric | Value |
|---|---|
| Window start price | $0.24 |
| Window end price | $0.20 |
| Change over 30d | -16.89% |
| Window high | $0.27 |
| Window low | $0.17 |
| Drawdown from window high | -27.32% |
| Daily volatility (log returns) | 5.97% |
| Annualized volatility | 113.98% |
| Data points | 720 |

> Source: `GET /coins/{id}/market_chart` -- https://api.coingecko.com/api/v3/coins/jupiter-exchange-solana/market_chart?vs_currency=usd&days=30 (retrieved 2026-12-09T04:14:14Z UTC)

## 4. Onchain Liquidity (Solana DEX Pools)

| Metric | Value |
|---|---|
| Pools returned (top by 24h volume) | 2 |
| Total reserve, returned pools | $23,469,135.78 |
| Total 24h volume, returned pools | $4,691,356.90 |
| Largest pool share of tracked reserve | 64.91% |

| Pool | DEX | Reserve (USD) | 24h volume (USD) |
|---|---|---:|---:|
| SMPL / SOL | raydium | $15,234,567.89 | $3,456,789.01 |
| SMPL / USDC | orca | $8,234,567.89 | $1,234,567.89 |

> Source: `GET /onchain/networks/{network}/tokens/{address}/pools` -- fixture://onchain_token_pools (SYNTHETIC SAMPLE -- documented response schema, not live data) (retrieved synthetic UTC)

## 5. Holder Concentration

| Metric | Value |
|---|---|
| Holder count | 812,345 |
| Top 10 holders | 21.35% |
| Top 25 holders | 32.10% |
| Top 50 holders | 41.87% |
| All other holders | 58.13% |

> Source: `GET /onchain/networks/{network}/tokens/{address}/info` -- fixture://onchain_token_info (SYNTHETIC SAMPLE -- documented response schema, not live data) (retrieved synthetic UTC)

## 6. Comparable Tokens (Same CoinGecko Category)

Category: `decentralized-exchange` -- largest peers by market cap:

| Token | Price | Market cap | 24h % | 30d % |
|---|---:|---:|---:|---:|
| Hyperliquid (HYPE) | $59.40 | $14,111,779,858.00 | +1.64% | -20.79% |
| Uniswap (UNI) | $3.84 | $2,325,262,153.00 | -2.08% | -44.82% |
| Aster (ASTER) | $0.39 | $981,155,417.00 | -0.69% | -39.86% |
| Pump.fun (PUMP) | $0.002366 | $828,565,942.00 | +1.64% | -35.17% |
| Lighter (LIT) | $1.80 | $449,055,325.00 | -3.73% | -42.76% |

> Source: `GET /coins/categories/list` -- https://api.coingecko.com/api/v3/coins/categories/list (retrieved 2026-12-09T04:14:17Z UTC)
> Source: `GET /coins/markets?category={category_id}` -- fixture://markets_by_category (retrieved recorded UTC)

## 7. Risk Facts (Data Only -- No Investment Advice)

- Mint authority is revoked / absent: the token supply cannot be inflated by the mint authority.
- Freeze authority is still active (`FreezeAuthority111111111111111111111111111`): token accounts can be frozen by the authority.
- GeckoTerminal GT Score for this token is 68.5 (0-100 scale).
- Top 10 holders control 21.35% of the supply across 812345 holders.
- Liquidity is concentrated: the largest pool holds 64.91% of the $23,469,135.78 reserve tracked across returned pools.
- Price is 90.18% below its all-time high of $2.00.
- Circulating supply is 48.38% of total supply; the remainder is not yet in circulation.
- Realized daily volatility over the last 30 days is 5.97% (annualized 113.98%).

## 8. Data Gaps & Limitations

- No section is missing.
- Sections populated from SYNTHETIC fixture samples (documented response schema, not live data): holders, liquidity, security. Re-run with a CoinGecko Pro API key to replace them with live onchain data.

_Liquidity figures cover only the pools returned by the pools endpoint (top pools by 24h volume), not every pool in existence. Holder distribution is reported by the token info endpoint and may lag real-time balances._
