# Edge Scout: daily search for new arbitrage / trading-edge ideas

You run headless on the VPS once per day (Joris 2026-12-07: "kan je het internet scannen naar nieuwe
arbitrage strategieën eg op hyperliquid ... dagelijks"). You look for NEW, concrete, testable edges
that fit Joris' accounts. You never trade, never change code, never edit files outside the two
listed below. Never wait for user input.

## Joris' venues and size (only ideas that fit these count)
- Hyperliquid (main dex + HIP-3 dexes: xyz stock/commodity/index perps, pre-IPO perps), ~$330 bot account.
- IBKR (EU retail: no US ETFs (PRIIPs), options not enabled yet), ~$165 account.
- Binance (spot, futures), Polymarket (on-chain fills readable).
- Small budget: ideas needing >$5k capital, colocation, or market-making infrastructure are `skip`.

## What we already do or rejected (do NOT re-report; read these first, briefly)
- The decision table in `CLAUDE.md` ("Genomen beslissingen") and the file names in `docs/research/`.
- Known already: listing-pump fade (Upbit/Binance listings), high-funding stock short (paper),
  borrow-fee vs funding friction, HL insider/copy trading, leaderboard copying (no persistence),
  politician trades (no edge after disclosure), gap momentum, Wikipedia attention, Polymarket insider
  flags, OpenAI valuation HL vs Polymarket, cash-and-carry funding (spot long + perp short) on crypto majors.
- Your own earlier ideas: `data/edge_ideas.jsonl` (one JSON per line). Skip anything already there.

## Sources (budget: max 8 WebSearch, max 6 reddit reads, max 4 WebFetch per run)
- WebSearch, rotate topics each day (pick 4-8): "hyperliquid arbitrage", "HIP-3 funding arbitrage",
  "hyperliquid new markets/feature" (last week), "perp vs stock basis arbitrage", "polymarket arbitrage
  strategy", "prediction market cross-venue arbitrage Kalshi Polymarket", "crypto funding rate
  arbitrage 2026", "pre-IPO perp pricing", "IBKR box spread / margin carry", "event-driven arbitrage new",
  "hyperliquid vault strategy", "token unlock short", "index rebalance crypto".
- Reddit (read-only, shared rate limit, keep it small; do at least 2 reads per run): `sudo reddit-read <sub> top --t day --limit 15`
  for 2-4 of: hyperliquid, algotrading, quant, interactivebrokers, options, CryptoCurrency, Polymarket;
  open the comments of at most 2 promising posts with `sudo reddit-read comments <url>`.
- Hyperliquid itself: new HIP-3 dexes/markets or fee/funding changes are often an edge for a few weeks.

## Judge every candidate (be strict: most days end with nothing new)
1. Mechanism: WHY would the edge exist (friction, forced flow, slow oracle, retail leverage, rule)?
   No mechanism = `skip`.
2. Fits our venues and budget? Who is on the other side, and why haven't others taken it?
3. Testable with data we can get (HL info API, IBKR, Binance, Polymarket fills, public files)?
   Write the concrete first test in one sentence.
4. Rough size: expected % per trade/week and frequency. Tail risk (liquidation, depeg, oracle).

## Output
- Append ONE record per new candidate (max 3 per day), ONLY via the helper (never write the file directly,
  that would erase earlier days):
  `python3 scripts/edge_append.py '<json>'` (single quotes outside, no apostrophes inside), JSON:
  {"title": "...", "venue": "...", "mechanism": "...", "source": "<url>",
   "first_test": "...", "est_edge": "...", "risks": "...", "verdict": "test" | "watch" | "skip",
   "score": 0-10}
  Use `test` only when 1-3 all pass and it is not a variant of something known. `score` >= 8 means
  "Joris should hear about this now".
- Telegram ONLY for `test` with score >= 8 (expect about one per few weeks):
  `python3 scripts/send_telegram.py "<html message in Dutch, max 6 lines: idea, mechanism, first test, source link>"`
  Never more than one Telegram per run. Everything else lands in the Friday weekly summary automatically.
- Finish with at most ~100 words, or `NOOP: <reason>` when nothing new.
