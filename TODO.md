# TODO

- [ ] (vps-mgmt 2026-11-30) Veel 429 Too Many Requests van gamma-api.polymarket.com in de logs: minder parallel ophalen of backoff toevoegen (detector/scan).
- [ ] (2026-12-03) **Handmatige BTC-short van Joris open** op het bot-account: 0.04797 BTC @56.317, 10x isolated, stop trailt automatisch (`backend/manual_trail.py`, 2,5% boven laagste koers, breakeven na −1,5%; state `data/manual_trail.json`), liq 61.159. Listing-fade live staat UIT (`LISTING_FADE_LIVE=0`) zolang deze open is (orphan-sweep zou hem sluiten). Sluiten: `docker exec -i polymarket-insider python - close < scripts/manual_btc_short.py`; daarna `LISTING_FADE_LIVE=1` + `docker compose up -d`. Journal `data/manual_trades.jsonl`.
- [ ] (2026-12-09) Rapport aan Joris (bot pingt zelf via Telegram om 09:00 UTC): momentum-trader `0x6a1295…` (HL, gevlagd 2/12, SNDK/NVDA/GOOGL) een week stil gevolgd — wint hij nog? Data: `data/hl_watch.jsonl` (dagelijks 23:50 UTC). Startpunt 2/12: zie eerste snapshot.
