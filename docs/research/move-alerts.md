# Move alerts + "buy the rumor, sell the news" (2026-12-09)

**Aanleiding.** Op 8/12 zakte xyz:NET (Cloudflare) na de Amerikaanse sluiting van $387 naar $352,5 (−9%) op een gerucht op X. Niets van ons zag het:
- de X-monitor volgt ~35 vaste accounts;
- de sentinel las het Cloudflare-verhaal als BTC-nieuws;
- de insider-detector zoekt alleen verse wallets.

Joris: *"ik wil dit soort drops niet missen"* en *"buy the rumor, sell the news, ik wil dit doen"*.

## Tijdlijn NET 8-9/12 (UTC, xyz:NET 15m)

| Tijd | Wat | Prijs |
|---|---|---|
| 21:00 | Amerikaanse slot | ~$376 |
| 22:00 | De verkoop begint al vóór de grote tweet | $370 → $365 |
| 22:15 | @andyyy (87k volgers): "Cloudflare hacked." (6,5k likes) | ~$365-368 |
| 23:11-23:42 | "Cloudflare down"-posts, breach-claims | $366 |
| 23:30-23:45 | Hoofdbeen | → $352,5 |
| 00:15-00:24 | Debunk ("fake Cloudflare is hacked shitposting"), Cloudflare: "geen wijdverspreide incidenten" | terug naar $367 |
| 9/12 08:00 | | $357,7 |

Een short op de tweet (~$367) die sloot op de ontkenning had ~+3% opgeleverd (n=1).

## Wat er gebouwd is

**`backend/move_alert.py`** (elke minuut):
- **Markten**: alle HIP-3-markten (xyz, io, para) met ≥$2M volume per dag, plus BTC en ETH. Leveraged ETF's zijn uitgesloten.
- **Meting**: aandelen worden gemeten **ten opzichte van xyz:XYZ100**, zodat een marktbrede daling niet 40 alerts geeft.
- **Trigger**: een beweging over 15 of 60 min ≥ K × de normale 15m-σ (3 dagen) én boven een vloer:

| | K | 15 min | 60 min |
|---|---|---|---|
| Aandelen buiten Amerikaanse beursuren | 6 | 2,5% | 3% |
| Aandelen tijdens beursuren of Aziatisch genoteerd | 9 | 5% | 7% |
| Macro (grondstoffen, FX, indexen, rentes) | 6 | 2% | 3% |
| BTC/ETH | 6 | 2% | 3,5% |

- **Afkoeling en maxima**: 3u per markt, tenzij de beweging nog een vloer verder loopt. Maximaal 10 berichten per dag. ≥4 markten tegelijk geeft één gebundeld bericht.
- **Bij een trigger**:
  - een gerichte X-zoektocht (bedrijfsnaam/cashtag, laatste 3u, meest geliked) plus Google News-koppen;
  - één Telegram-bericht;
  - een sentinel-trigger.
- **Uitkomsten** na 1u, 4u en 24u gaan naar `data/move_alerts.jsonl`. Status: `/api/move-alert/status`.
- **Kalibratie**: 50 dagen 15m-candles, 73 markten. Vóór bundelen ~5 meldingen per dag; NET 8/12 23:30 vuurt.

**X-monitor**: een tweede virale zoektocht door alle accounts op bedrijfsproblemen (hacked, breach, outage, fraud, halt, SEC-onderzoek...), ≥2000 likes, elke 15 min. De judge geeft een zich verspreidend gerucht score 6-7.

**Event-trader-klasse `rumor_move`** (papier):
- Richting: die van het gerucht.
- Sluiten: de sentinel sluit met `python -m backend.event_trader close <id> "<reden>"` zodra er een bevestiging of ontkenning is ("sell the news"); anders na 1 dag.
- Live pas na genoeg papieren gevallen en een besluit van Joris.

## Open vragen
- Komt de prijsbeweging meestal vóór of na het gerucht? Bij NET begon de verkoop ~15 min vóór de grote tweet, en het hoofdbeen kwam 75 min erna.
- Veert een ontkend gerucht volledig terug? NET: gedeeltelijk.
