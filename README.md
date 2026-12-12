# Saring — Solana Token Due-Diligence Agent

*Saring* is Indonesian for "to filter / to screen". Give it a Solana token
ticker or mint address; it pulls onchain data from the CoinGecko API and
writes a short due-diligence memo — a **transparent composite risk score
(0–100) with every component shown**, copycat-aware ticker resolution,
liquidity, holder concentration, security flags (mint/freeze authority,
honeypot), 24h price history, and same-category peers — where **every
number cites the exact CoinGecko endpoint and field it came from**. Memos
are written in English by default or Indonesian with `--lang id`.

Built for the Superteam Earn "Long Tail" hackathon, Coingecko track
("AI Agents with Coingecko Data").

![Saring memo for BONK: ticker disambiguation and transparent risk score](docs/screenshots/bonk-en.png)

*Live run, 12 Dec 2026: `python3 -m agent BONK` resolves the real Bonk mint, warns about the copycat sharing the ticker, and scores it 38.3/100 (Moderate) with every component shown.*

![Saring memo for the copycat BONK mint: 56.4/100 High](docs/screenshots/copycat-en.png)

*The copycat mint from the warning above, scored directly: 56.4/100 (High) — top-10 holders control 100%, total DEX reserve $16.59.*

![Saring memo in Indonesian](docs/screenshots/bonk-id.png)

*The same BONK memo in Indonesian (`--lang id`).*

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env   # then put your CoinGecko API key in .env
```

Only one dependency (`requests`); everything else is Python stdlib.
Plain REST only — no SDK, MCP server, or agent skill required.

## Usage

```bash
# Live, by ticker (resolved to a mint via pool search)
python -m agent BONK

# Live, by mint address
python -m agent DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263

# Indonesian memo
python -m agent BONK --lang id

# Demo mode: labeled fixture data, no API key needed
python -m agent FIXT --demo
```

- English is the default memo language; `--lang id` switches to Indonesian.
- Without `COINGECKO_API_KEY` the CLI automatically runs in demo/fixture mode
  and says so in the output. Fixture numbers are invented and labeled as such.
- Optional LLM memo writing: set `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`
  in `.env` (any OpenAI-compatible endpoint). Without them, a deterministic
  template writes the memo — a CoinGecko key alone is enough to run.
- Key tiers: `--tier pro` (default) for Analyst/paid keys
  (`pro-api.coingecko.com`, header `x-cg-pro-api-key`); `--tier demo` for free
  Demo keys (`api.coingecko.com`, header `x-cg-demo-api-key`).
- Ticker resolution is copycat-aware. Every distinct mint sharing the exact
  symbol (either side of the searched pools; a leading `$` in the symbol is
  ignored) is verified with token-level data and ranked by GT Verified, then
  FDV/market cap, total reserve and holder count — never by pool reserve
  alone, which counts both sides of a pool and lets a copycat paired with a
  valuable quote token outrank the real token. When several mints share a
  ticker, the memo opens with a disambiguation warning naming the selected
  mint, the numbers behind the choice, and the largest other candidate.
  Mint-address input skips resolution entirely.

## Transparent risk score

Every memo opens with a composite risk score from **0 (safest) to 100
(riskiest)**: Low < 25, Moderate 25–<50, High 50–<75, Extreme ≥ 75. It is a
plain weighted sum of ten components, each computed only from data the agent
already collected, and each printed in the memo with its raw value, points
and source — so anyone can recompute the score by hand from the memo alone.
That auditability is the point: no black box.

| Component | Weight | Scoring (fraction of weight) |
|---|---|---|
| Top-10 holder concentration | 22 | <10%: 0 · 10–<20%: 20% · 20–<35%: 45% · 35–<50%: 65% · 50–<70%: 85% · ≥70%: 100% |
| Liquidity / FDV | 18 | ≥20%: 0 · 10–<20%: 15% · 5–<10%: 35% · 2–<5%: 55% · 0.5–<2%: 75% · <0.5%: 100% |
| Honeypot flag | 12 | yes: 100% · no: 0 |
| GT Score (inverted) | 10 | linear: (100 − GT Score) / 100 |
| Mint authority active | 8 | active: 100% · revoked: 0 |
| Freeze authority active | 8 | active: 100% · revoked: 0 |
| Top pool age | 6 | ≥180d: 0 · 90–<180d: 25% · 30–<90d: 50% · 7–<30d: 75% · <7d: 100% |
| Drawdown from 24h high | 6 | ≥−2%: 0 · −5–<−2%: 25% · −10–<−5%: 50% · −20–<−10%: 75% · <−20%: 100% |
| GT Verified | 5 | verified: 0 · not verified: 100% |
| 24h volume / liquidity | 5 | <0.01x: 100% (near-dead) · 0.01–<0.05x: 60% · 0.05–3x: 0 · >3–10x: 40% · >10x: 75% (extreme churn) |

Rules that keep it honest:

- **Missing data is never invented and never silently zero.** A component
  with no data (e.g. `is_honeypot` is often null) scores the neutral half
  of its weight and is labeled `no data (neutral half weight)` in the memo.
- If the Analyst-only `top_holders` endpoint is unavailable, concentration
  falls back to `holders.distribution_percentage.top_10` from token info,
  and the citation in the memo says so.
- Known limits, stated plainly: liquidity is DEX reserve only (CEX depth is
  not counted, so large tokens with mostly-CEX liquidity score worse on
  liquidity/FDV), and top-10 concentration includes treasury/team/exchange
  wallets when they hold that much. The components are shown precisely so a
  reader can discount those effects themselves.

Live example (2026-12-12, Analyst key): **BONK 38.3 Moderate** (top-10
40.39% → 14.3/22, liquidity/FDV 0.77% → 13.5/18, honeypot no data → 6.0/12)
versus a **BONK copycat mint 56.4 High** (top-10 100% → 22.0/22,
liquidity/FDV ~0% → 18.0/18, not GT Verified → 5.0/5) and **JUP 43.7
Moderate** (top-10 64.71% and liquidity/FDV 0.22% dominate, GT Score 89.61
pulls it back down).

## How Coingecko API is used

All data comes from the CoinGecko REST API (network ID `solana` for onchain
endpoints). Endpoint paths and plan requirements below were verified against
[docs.coingecko.com](https://docs.coingecko.com) on 2026-12-12.

| Endpoint | Used for | Plan | Docs |
|---|---|---|---|
| `GET /onchain/search/pools?query=&network=solana&include=base_token,quote_token,dex` | Resolve ticker/name/address to a mint | Demo + paid | [search-pools](https://docs.coingecko.com/reference/search-pools.md) |
| `GET /onchain/networks/solana/tokens/{address}?include=top_pools` | Price, FDV, market cap, total reserve, 24h volume | Demo + paid | [token-data](https://docs.coingecko.com/reference/token-data-contract-address.md) |
| `GET /onchain/networks/solana/tokens/{address}/info` | GT Score, holder count/distribution, mint/freeze authority, honeypot flag | Demo + paid | [token-info](https://docs.coingecko.com/demo/reference/token-info-contract-address) |
| `GET /onchain/networks/solana/tokens/{token_address}/pools?include=dex` | Pool list, top-pool liquidity, buys/sells, pool age | Demo + paid | [top-pools](https://docs.coingecko.com/reference/top-pools-contract-address.md) |
| `GET /onchain/networks/solana/tokens/{address}/top_holders?holders=10` | Exact top-10 holder concentration | **Analyst and above** | [top-holders](https://docs.coingecko.com/reference/top-token-holders-token-address) |
| `GET /onchain/networks/solana/pools/{pool_address}/ohlcv/hour?limit=24&currency=usd&token={mint}` | 24h hourly candles, drawdown from high | Demo + paid | [pool-ohlcv](https://docs.coingecko.com/reference/pool-ohlcv-contract-address.md) |
| `GET /coins/{id}` | Token categories for peer comparison | Demo + paid | [coins-id](https://docs.coingecko.com/reference/coins-id) |
| `GET /coins/categories/list` | Map category name → category ID | Demo + paid | [categories-list](https://docs.coingecko.com/demo/reference/coins-categories-list) |
| `GET /coins/markets?vs_currency=usd&category={id}` | Same-category peers by market cap | Demo + paid | [coins-markets](https://docs.coingecko.com/reference/coins-markets) |

Base URL / auth by tier (per
[Data Delivery Methods](https://docs.coingecko.com/docs/data-delivery-methods.md)):
Analyst/paid keys use `https://pro-api.coingecko.com/api/v3` with header
`x-cg-pro-api-key`; Demo keys use `https://api.coingecko.com/api/v3` with
header `x-cg-demo-api-key`. Mixing key type and base URL is rejected
(error 10010/10011).

Notes:

- `top_holders` is Analyst-plan-and-above (beta; max 40 holders on Solana).
  With a Demo key the agent degrades gracefully and uses the holder
  distribution from token `info` instead.
- Derived metrics (liquidity/FDV, volume/liquidity, top-10 share, drawdown
  from 24h high, pool age, buy/sell ratio) and the composite risk score are
  computed locally and labeled `derived` with their input fields.
- Pagination beyond 10 pages on search/top-pools requires Analyst+; this
  agent only reads page 1.

## How Solana is used

The subject of every memo is a Solana SPL token. The agent works with Solana
mint addresses, resolves tickers to mints through Solana DEX pools
(`network=solana`), and reads Solana-specific security signals — mint
authority, freeze authority, holder concentration — plus liquidity across
Solana DEXes (Raydium, Orca, Meteora, PumpSwap, …) via CoinGecko's onchain
(GeckoTerminal) data. No wallet connection or transaction signing is involved;
the agent is read-only.

## Attribution

Data provided by [CoinGecko](https://www.coingecko.com). This project is not
affiliated with or endorsed by CoinGecko or Superteam. Memos are research
aids, not financial advice.

## Project layout

```
agent/
  cli.py        # argument parsing, demo/live switch
  coingecko.py  # plain-REST client + endpoint wrappers
  analyze.py    # fact collection, derived metrics, transparent risk score
  memo.py       # LLM memo writer + deterministic template fallback (en/id)
  fixtures.py   # labeled demo data mirroring documented response shapes
```
