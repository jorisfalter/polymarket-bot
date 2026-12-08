# Event-trader: alle asset classes op Hyperliquid (2026-12-08)

Joris: *"wat met alle andere commodities, alle stocks, bonds, kortom alle asset classes die Hyperliquid heeft"*. Code: `backend/event_trader.py`; de sentinel stelt voor (`scripts/sentinel.md`).

## Wat Hyperliquid heeft (dex `xyz`, plus `io`/`para` voor pre-IPO)
- **Aandelen** (~90 met >$200k/dag): NVDA, TSLA, MU, SNDK, GOOGL, AAPL, META, MSFT, AMD, ORCL, NET, PLTR, ... plus Koreaanse/Japanse/Chinese namen (SKHX, SMSN, KIOXIA, CXMT, SOFTBANK, HYUNDAI).
- **Indexen/ETF's**: SP500, XYZ100, JP225, KR200, EWY, EWZ, EWT, SMH, SOXL/SOXS, TQQQ.
- **Grondstoffen**: BRENTOIL, CL, NATGAS, GOLD, SILVER, COPPER, PLATINUM, PALLADIUM. Geen landbouw.
- **FX**: EUR (EUR/USD), GBP (GBP/USD), JPY (USD/JPY, long = yen zwakker).
- **Obligaties**: alleen TLT (20j+ Treasuries, long = rente omlaag).
- **Pre-IPO**: ANT, OAI, SPCX, MINIMAX, ZHIPU, UNITREE, ...
- **Crypto**: ~180 perps op de hoofdbeurs.

## Klassen

| Klasse | Modus | Bewijs |
|---|---|---|
| `oil_sustained_disruption` | live (JA) | 5/5, +14,2%/10d |
| `btc_monetary_liquidity` | live (JA) | n=2, +10,8% |
| `gold_monetary_liquidity` | papier | n=9, +2,6%/10d, 7/9 (`gold-events.md`) |
| `oil_supply_return`, `crypto_security_shock`, `company_news_cascade`, `commodity_supply_shock` | papier | ongetest of n=1 |
| **`any_event`** | papier, stil | alles daarbuiten, met `asset_class` + `event_type` |

`any_event` is de leermachine: elk materieel event met een richting op elke HL-markt wordt een papieren trade (geen Telegram, wel in het vrijdagoverzicht per klasse). Na genoeg gevallen per `asset_class`/`event_type` zien we welke soorten werken; die krijgen een backtest en eventueel een eigen live-klasse.

## Wat al getest is (geen regel zonder oorzaak)
- Volatiliteit alleen: niets (`volatility-triggers.md`).
- Bedrijfsmeldingen SEC: geen mechanische regel (`company-event-drift.md`).
- Goud: oorlog niets, geldoperaties wel (`gold-events.md`).
- Olie: alleen echt wegvallend aanbod (`oil-geo-spikes.md`).

## Open onderzoek (niet gedaan)
- Systematische eventdatums via GDELT (BigQuery, binnen het budget van `bq_guard.py`) in plaats van met de hand gekozen lijsten.
- Per asset class de grootste terugkerende eventtypes: JPY-interventies, mijnsluitingen (koper), LNG-uitval (gas), Fed/CPI-verrassingen (TLT, indexen), pre-IPO-nieuws (S-1, financieringsronde).
