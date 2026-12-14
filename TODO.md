# TODO

- [ ] (vps-mgmt 2026-11-30) Veel 429 Too Many Requests van gamma-api.polymarket.com in de logs: minder parallel ophalen of backoff toevoegen (detector/scan).
- [ ] (2026-12-03) **Handmatige BTC-short van Joris open** op het bot-account: 0.04797 BTC @56.317, 10x isolated, stop trailt automatisch (`backend/manual_trail.py`, 2,5% boven laagste koers, breakeven na −1,5%; state `data/manual_trail.json`), liq 61.159. Listing-fade live staat weer AAN (3/12 ~09:30 UTC): handmatige coins (`manual_trail.json` active) worden genegeerd door orphan-sweep/flat-check, hedge gaat dan via ETH i.p.v. BTC. Sluiten: `docker exec -i polymarket-insider python - close < scripts/manual_btc_short.py`;  Journal `data/manual_trades.jsonl`.
- [ ] (2026-12-09) Rapport aan Joris (bot pingt zelf via Telegram om 09:00 UTC): momentum-trader `0x6a1295…` (HL, gevlagd 2/12, SNDK/NVDA/GOOGL) een week stil gevolgd — wint hij nog? Data: `data/hl_watch.jsonl` (dagelijks 23:50 UTC). Startpunt 2/12: zie eerste snapshot.
- [ ] 2026-12-04: one-off cron `p2pk_history.py` (08:10 UTC) uit crontab van app halen nadat hij gedraaid heeft; resultaat in /home/app/sentinel/p2pk_history.json aan Joris uitleggen.

## Dumb Money-update 18/11-14/12 (via mac:vps-mgmt, 14/12, context, geen opdracht)
- Social-arb kandidaten voor consumer-lane: Chipotle teflon-grills (smaakklachten, CMG), Sonic 4-film (JAKK), IMAX als merk, Toast/DoorDash AI-restaurant.
- Thema's: cybersecurity 2027 (S, BUG) — past bij Joris' cyber-view; physical-AI bottlenecks small/mid-cap (INOD); $SPWH conviction doc.
