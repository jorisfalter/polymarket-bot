# Research — Trading Strategies & Ideas

Distilled summaries of trading strategies, insider patterns, and platform ideas we've encountered. Each file is a 1–2 page concise take-away + source link. When you find a new strategy worth remembering, add a file here rather than pasting raw screenshots/HTML.

| File | Core idea |
|---|---|
| [0xricker-quant-math.md](0xricker-quant-math.md) | Markov chain state-persistence + Kelly sizing. Three wallets made $1.33M in 30 days. |
| [movez-copy-trading-algo.md](movez-copy-trading-algo.md) | Mispricing formula `δ = actual win rate − implied prob`. Real edge is 80–99¢, not 0.1–50¢. |
| [car-on-x-infinite-money-glitch.md](car-on-x-infinite-money-glitch.md) | Daily-resolving markets with long Yes-streaks priced 92–95¢ = free money if sized right. |
| [paris-weather-case.md](paris-weather-case.md) | Météo-France tampering (Apr 2026). Inspired the Asymmetric Bet detector signal. |
| (Crypto carry strategies moved to [`docs/crypto-strategies.md`](../crypto-strategies.md)) | Promoted to top-level playbook. |
| [polymarket-derivatives-platform.md](polymarket-derivatives-platform.md) | Brainstorm: Deribit-style derivatives platform built on top of Polymarket. |
| [aschenbrenner-situational-awareness.md](aschenbrenner-situational-awareness.md) | AGI-by-2027 essay. Intellectual backbone for the Power/Nuclear AI-infra watchlist bucket. |
| [macro-event-btc-bot.md](macro-event-btc-bot.md) | Macro/policy-nieuws → LLM-extractie → deterministische gate → intraday leveraged BTC op apart sub-account. |
| [levine-preying-on-leveraged-etfs.md](levine-preying-on-leveraged-etfs.md) | LETF close-rebalance loop (Korea/SK Hynix). BTC-angle + US next-day reversion getest: te dun. Watch: nieuwe single-stock LETF-lanceringen. |
| [earnings-gap-drift.md](earnings-gap-drift.md) | PEAD: gap-up ≥5% in liquide tech → +1.19% excess in 3d (t=2.9, n=266). Long-only, entry close gap-dag, hold 3d. Sterkste geteste signaal. |
| [oil-geo-spikes.md](oil-geo-spikes.md) | Olie-spikes: alleen aanhoudende fysieke flow-reductie continueert (5/5, +14.2% d10); dreiging/risk-premium rot weg. "Koop barrels, geen headlines." |
| [camillo-social-arbitrage.md](camillo-social-arbitrage.md) | Social arbitrage (Camillo, MFM jul 2026). Wikipedia-aandachtspiek → aandeel: geen edge (n=157, alle t<1.5). Gebouwd als judgement-lane (dagelijkse Claude-sentinel, paper, /stocks). |

| [small-niche-and-classic-strategies.md](small-niche-and-classic-strategies.md) | Listing-familie (n=177) en 9 klassieke strategieën na kosten: listing-fade zwakker dan gedacht (+1,0%, t=0,9), alleen ETF-trend haalt de lat. |

| [relative-value-scan.md](relative-value-scan.md) | Jane Street-scan: prijsgaten en funding-verschillen na kosten weg; dunne HIP-3-markten geven makers 20-56 bps (nog niet bewezen). |

| [hip4-outcome-pricing.md](hip4-outcome-pricing.md) | Prijsweddenschappen op Hyperliquid tegen echte opties: niet te duur, verschillen van enkele centen, diepte $1-$150. Geen bot. |

| [cuba-proxies.md](cuba-proxies.md) | Welke markten met ons geld bewegen bij een Amerikaanse actie tegen Cuba: geen goede proxy op Hyperliquid. |

## Adding a new research doc
1. One file per idea. Name it `<author>-<topic>.md` or `<case-slug>.md`.
2. Start with `**Source:** <url>` line so we can trace back.
3. Include: core claim, the actual math/rule/pattern, why it works, applicability to our bot.
4. Delete the raw archive (HTML, PNG, PDF) once the summary captures the content — we don't need 8MB of Twitter scrape when 2KB of markdown has the signal.
5. Add a row to the table above.
