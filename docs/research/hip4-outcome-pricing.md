# Zijn de prijsweddenschappen op Hyperliquid (HIP-4) te duur? (2026-12-26)

Vraag: betalen gokkers daar te veel, zoals particulieren met opties in India? Als dat zo is: NEE kopen en afdekken.
Scripts: `scripts/hip4_scan/` (1 t/m 5, in één werkmap draaien). Kosten: alleen bij sluiten/afrekenen, klein.

**Antwoord: nee, niet aantoonbaar. Geen bot.**

Onafhankelijke prijs (kans op aanraken vóór 1/1, uit optie-iv op dezelfde afstand):

| JA-weddenschap | HL (midden) | opties 31/12 of 1/1 | verschil |
|---|---|---|---|
| BTC 45.000 | 0,280 | 0,315 (Deribit) | -3,5c |
| BTC 55.000 | 0,132 | 0,142 (Deribit) | -1,0c |
| S&P 7.500 | 0,255 | 0,229 (SPY) | +2,6c |
| S&P 7.300 | 0,348 | 0,406 (SPY) | -5,8c |
| goud 3.600 | 0,707 | 0,673 (GLD) | +3,4c |
| goud 3.700 | 0,517 | 0,584 (GLD) | -6,7c |
| olie 77,5 | 0,287 | 0,345 (USO) | -5,8c |
| olie 82,5 | 0,617 | 0,613 (USO) | +0,4c |

- JA is dus eerder iets te goedkoop dan te duur. De beursopties zijn slotkoersen van 24/12, HL is van 26/12; enkele centen verschil valt binnen de meetfout.
- Eerste kansmodel (beweeglijkheid 14/45 dagen) zei "JA 7-10 cent te goedkoop", S&P 21-25 cent. Dat was vooral modelfout: opties prijzen de rustige kerstweek al in.
- Afgedekt JA kopen in de afgelopen weken: gemiddeld -8,7 cent, 3 van 30 markten positief. Vertekend: alleen weddenschappen die nog NIET geraakt zijn, zijn te zien. Dus ook geen bewijs dat NEE kopen werkt.
- Koershistorie van afgerekende weddenschappen is via de API niet meer op te vragen; een eerlijke backtest kan alleen door zelf op te nemen.
- Op de beste prijs staat $1 tot $150, dus ook een echte fout zou weinig opleveren.
- BTC-dagweddenschappen (fox) tegen Deribit: verschillen -7 tot +5 cent, beide kanten op, bij enkele tot tientallen dollars diepte.
