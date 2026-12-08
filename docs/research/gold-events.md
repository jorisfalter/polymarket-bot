# Goud na wereld-events (2026-12-08)

Joris: *"en goud als klasse?"* Script: `scripts/research/gold_events_bt.py` (GC=F, 2008-2026).

## (a) Grote goud-dagen alleen (≥ ±2,5%, n=100 omhoog / 119 omlaag)
Geen doorloop: na een stijging d10 −0,15% (t=−0,3), na een daling d10 nog −0,68% verder (t=−1,6, zwak). Zelfde als bij crypto en olie: de prijsbeweging zelf is geen signaal.

## (b) Per soort event (instap op het slot van de eerste sessie die kon reageren)

| Soort | n | Reactiedag | d5 | d10 | d10 > 0 |
|---|---|---|---|---|---|
| Oorlog / geopolitieke schok (Krim, Abqaiq, Soleimani, Oekraïne, Hamas, Iran 2024-25) | 11 | +0,8% | +0,0% | +0,5% | 6/11 |
| **Geldoperatie** (QE1-3, okt 2019 T-bills, maart 2020, BoE-gilts, BTFP) | 9 | +0,6% | +2,2% | **+2,6%** | **7/9** |
| Verkrapping (taper tantrum, hawkish Fed) | 5 | 0,0% | −1,4% | −0,7% | 3/5 |
| Financiële stress / crashdag | 9 | +0,1% | +1,5% | +4,8% | 6/9, spreiding −6% tot +15% |

## Conclusie
- **Oorlog → goud kopen werkt niet**: de reactie zit in de eerste dag, daarna niets. Zelfde regel als olie ("koppen zijn geen vaten").
- **Geldoperaties werken wel voor goud**, net als voor BTC (zelfde klasse, zelfde trigger). Klein en met de hand gekozen (n=9, datums uit geheugen/bekende events, dus selectie-risico).
- Crashdagen: gemiddeld positief maar onvoorspelbaar (maart 2020: eerst −11%).
- **Besluit**: klasse `gold_monetary_liquidity` in de event-trader, **papier**, long xyz:GOLD 10 dagen, voorgesteld samen met `btc_monetary_liquidity`. Live pas na een track record of een bredere test.
