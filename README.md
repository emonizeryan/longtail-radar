# LongTail Radar

An AI agent that monitors Solana onchain activity through the CoinGecko API
and produces ranked token research reports — built for the **Long Tail:
AI Agents with Coingecko Data** hackathon (CoinGecko API x Superteam, Solana).

Every scan pulls Solana pools from CoinGecko's onchain endpoints (trending,
newly created, and top by 24h volume), scores each pool 0–100 across
liquidity depth, 24h volume, pool age, price momentum and transaction
count, attaches plain-English risk notes (thin liquidity, brand-new pool,
vertical pump, wash-trading smell, dead pool…), and writes a ranked
markdown + JSON report. **Data by CoinGecko** is attributed on every report.

Pure Python 3 standard library — no pip installs, no build step.

## Setup

```bash
git clone <this repo>
cd longtail-radar

# 1. Get a CoinGecko API key (hackathon builders: the access form linked
#    from the Superteam listing emails you an Analyst-plan key).
# 2. Provide it via the environment — never commit a real key:
cp .env.example .env   # then fill in COINGECKO_API_KEY, or simply:
export COINGECKO_API_KEY="your-key-here"
# Optional: export COINGECKO_API_PLAN=pro   (default: demo)
```

## Run it

```bash
# One-shot ranked report against the live API:
python3 radar.py scan

# One-shot report with the bundled sample dataset (no key needed — demo mode):
python3 radar.py scan --demo

# Continuous monitoring, a fresh report every 5 minutes:
python3 radar.py watch --interval 300

# Smoke tests:
python3 -m unittest test_radar -v
```

Reports land in `reports/` as `radar-<timestamp>.md` and `radar-<timestamp>.json`.
The CLI degrades gracefully: a missing key, HTTP 401/403 or a 429 rate limit
prints a clear message and exits cleanly — no tracebacks in normal operation.

## Demo mode

`--demo` runs the exact same scoring and reporting pipeline over
`sample_data.json`, a bundled dataset of 12 Solana pools in CoinGecko's
onchain response format (blue-chip SOL/USDC down to a brand-new micro pool,
a vertical pump, a wash-trading suspect and a dead pool). It exists so the
agent demonstrably runs end-to-end without an API key — for the demo video
and for judges.

## How CoinGecko API is used

CoinGecko data is the core of the product: every pool the agent scores,
ranks and reports on comes from the CoinGecko Onchain API. The client
(`coingecko.py`) calls exactly these endpoints on the Solana network:

| Endpoint | Used for |
|---|---|
| `GET /onchain/networks/solana/trending_pools` | Pools CoinGecko currently flags as trending |
| `GET /onchain/networks/solana/new_pools` | Freshly created pools (the "long tail" frontier) |
| `GET /onchain/networks/solana/pools?sort=h24_volume_usd_desc` | Deepest 24h-volume pools as the quality baseline |

Base URL and auth follow the plan: demo keys use
`https://api.coingecko.com/api/v3` with the `x-cg-demo-api-key` header;
pro keys use `https://pro-api.coingecko.com/api/v3` with `x-cg-pro-api-key`.
The key is read only from the `COINGECKO_API_KEY` environment variable and
is never hardcoded or committed (`.env` is gitignored, `.env.example`
contains placeholders only).

Fields consumed per pool: `reserve_in_usd` (liquidity), `volume_usd.h24`,
`price_change_percentage.h24`, `transactions.h24` (buys/sells),
`pool_created_at`, `base_token_price_usd`, `fdv_usd`, `market_cap_usd`,
plus base/quote token and DEX relationship IDs.

**Attribution:** every generated report carries the line "Data by CoinGecko",
in line with CoinGecko's attribution guide.

## How the score works

`scoring.py` blends five components (weights in parentheses):
liquidity depth (30, log-scaled $1K→$1M), 24h volume (25, log-scaled),
pool age (15, sweet spot a few hours to a week), momentum (15, rewards
healthy gains, punishes dumps and vertical pumps) and transaction count
(15, log-scaled). Risk notes are heuristic warnings layered on top —
they flag, they never hide: a high score with a scary note is shown as-is.

## What was built during the hackathon

Everything in this repo was built during the Long Tail hackathon window:
the CoinGecko onchain client with graceful 401/429 handling, the
five-component scoring engine with risk notes, the scan/watch CLI,
markdown + JSON report generation with attribution, the bundled demo
dataset and demo mode, and the unittest smoke suite. It is a new project
created for this hackathon, not an existing product.

## Project layout

```
radar.py          CLI agent (scan / watch), report rendering
coingecko.py      CoinGecko Onchain API client + pool normalization
scoring.py        0-100 radar score + plain-English risk notes
sample_data.json  bundled demo dataset (12 Solana pools)
test_radar.py     unittest smoke tests
.env.example      environment template (no real keys)
reports/          generated reports (gitignored)
```

> Risk notes are heuristics, not financial advice. Always verify token
> contracts, holders and liquidity yourself before trading anything.
