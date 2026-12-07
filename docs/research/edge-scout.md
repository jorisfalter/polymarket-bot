# Edge scout en losse arbitrage-ideeën (2026-12-07)

Joris: "Kan je het internet scannen naar nieuwe arbitrage strategieën eg op hyperliquid ... dagelijks".
Gebouwd: `scripts/edge_scout.sh` + missie `scripts/edge_scout.md`, cron als `app` om 06:30 UTC.
Headless Claude (sonnet) zoekt web + Reddit, beoordeelt mechanisme / past bij venues+budget / testbaar,
schrijft via `scripts/edge_append.py` naar `data/edge_ideas.jsonl` (append-only; de testrun schreef met
Write en zou elke dag overschrijven, daarom de helper). Telegram alleen bij `test` + score ≥8;
de rest in het vrijdag-weekoverzicht (`pm_chain_insider.weekly_summary`). Log `/home/app/sentinel/edge_scout.log`.

## Ideeën tot nu toe
| Datum | Idee | Oordeel | Waarom |
|---|---|---|---|
| 7/12 | **IBKR-margin + HL-funding carry**: aandeel kopen bij IBKR (margin ~4-5%), zelfde short op HL, funding 15-35%/j innen (IonQ, IREN, SOXL). Bron: r/interactivebrokers margin-post (Joris). | later | Werkt pas met kapitaal (op $165 een paar dollar/maand); funding kan omslaan (zie papieren funding-short lane). EU: geleend geld vaak niet opneembaar; IBKR liquideert zonder margin call; box spread is goedkoper lenen. |
| 7/12 | **Pre-IPO-perp vs IPO-open** (scout, score 4): SpaceX-perp ~6% boven Nasdaq-open, Cerebras 1-3%. | watch | n = een handvol IPO's, bronnen tegenstrijdig. Bij de volgende IPO met xyz-pre-IPO-markt op papier volgen (laatste perp-uur vs open). |
| 7/12 | **HIP-3 Growth Mode** (scout, score 3): >90% lagere taker fees op nieuwe HIP-3-markten sinds 19/11. | watch | Waarschijnlijk al door bots bezet. |
| 7/12 | Kalshi-Polymarket cross-venue arbitrage | skip | Afrekenregels verschillen, fees, kapitaal vast. |
| 7/12 | Short vóór token-unlocks | skip | Enige gevonden backtest (n=22) zonder edge. |
