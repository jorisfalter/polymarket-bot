# Proxy-markten voor een Amerikaanse actie tegen Cuba (2026-12-27)

Vraag (Joris): Polymarket-signalen volgen op plekken waar we wel geld hebben. Koersen via yfinance, t.o.v. slot vóór de gebeurtenis.

| Markt | Cuba-dooi 17/12/2014 d1 | Maduro gepakt 3/1/2026 d1 / d10 | Iran-aanval 28/2/2026 d1 / d10 |
|---|---|---|---|
| Brent (HL: xyz:BRENTOIL) | -0,1% | +1,7% / +5,6% | +7,3% / +42% |
| Goud (HL) | 0,0% | +2,8% / +6,1% | +1,2% / -3,5% |
| S&P 500 (HL) | +2,0% | +0,7% / +1,2% | +0,1% / -3,5% |
| BTC (HL) | -2,2% | +4,4% / +6,2% | +4,4% / +7,7% |
| LMT (io:LMT, ~$4k/dag) | -0,1% | +2,9% / +17% | +3,4% / -1,3% |
| NCLH (IBKR) | +4,6% | -0,9% / -3,4% | -10,5% / -24% |
| Sherritt (S.TO) | +26% | +4,3% / +13% | -5,3% / 0% |

- Drie gebeurtenissen = verhalen, geen statistiek. BTC-koersen zijn ma-slot t.o.v. vr/laatste weekdag.
- Geen proxy op HL hangt vooral aan Cuba. Olie bewoog bij Iran door de olie zelf; Cuba is geen olie-exporteur van betekenis.
- HERZ (vroeger CUBA, +29% in 2014) is nu Herzfeld Credit Income Fund: geen Cuba-proxy meer.
- Sherritt: meest directe link, maar betalingsproblemen, noodfinanciering, dreigende verwatering, CAD 0,20.
- Conclusie: geen automatische volg-trade. `scripts/cuba_watch.py` (tot 1/1/2027) logt HL-koersen bij elke melding.
