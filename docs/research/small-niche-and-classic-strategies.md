# Listing-familie en klassieke strategieën (2026-12-25)

Uitgangspunt (Joris): zoeken waar het voor Citadel/Jane Street te klein is. Regels vooraf vastgelegd in
`scripts/niche_bt/PREREG*.md`. Alles netto na kosten. Draait in de container met data in `/tmp/lf`.

## Listings en delistings (Binance-perps incl. verdwenen munten, 24u, BTC-hedge, 20% stop, funding mee)
| short na | n | gem. | mediaan | t |
|---|---|---|---|---|
| Upbit-listing, botregel (volgend vol uur) | 177 | +1,0% | +4,1% | 0,9 |
| idem, alleen munten die nu op HL staan | 79 | +2,5% | +5,2% | 1,6 |
| Upbit-listing, 5 min (vooraf vastgelegd) | 177 | +0,3% | +4,0% | 0,2 |
| Binance-listing, 5 min | 32 | -1,0% | +0,8% | -0,3 |
| Upbit-delisting + waarschuwing, 5 min, zonder funding | 97 | -0,5% | +0,6% | -0,5 |
| Binance-delisting, 5 min | 29 | +5,4% | +4,9% | 1,6 |

- Geen enkele haalt de lat (t>=2,5). Upbit-botregel per jaar: 2023 +5,7, 2024 +4,9, 2025 +1,1, 2026 -1,3%: vervaagt.
- De eerdere +4,4% (t=3,0, n=76) keek alleen naar munten die nu nog op HL staan, dus te gunstig.
- Latere instap (30 min, 2u, 4u) geeft +1,7 tot +2,1%, geen t boven 1,8; vijf varianten bekeken, dus geen bewijs. Botregel ongewijzigd.
- Binance-delistings: bijna geen van de munten staat op HL, en de staart is -20 tot -33%.
- Afwijking van PREREG: instap op het volgende volle uur (= wat de bot doet) pas achteraf toegevoegd.

## Klassieke strategieën
| strategie | per jaar | Sharpe | oordeel |
|---|---|---|---|
| Crypto-momentum 28d, top 50 | +30% | 0,69 | onder de lat, maxDD -51% |
| Crypto-reversal 1d | -61% | -1,38 | kosten en trend eten alles op |
| Crypto-trend 28d | +35% | 0,64 | onder de lat, loopt terug |
| Funding carry, maandag-achtige start | +40% | 1,02 | geluk met de weekdag |
| Funding carry, gespreid over 7 dagen | +19% | 0,57 | onder de lat |
| idem, HL punt-in-tijd sinds 2023-05 | +13% | 0,59 (t=1,1) | niet bewezen; met 5+5 posities -10% |
| Cash-and-carry BTC/ETH | +5,4%, laatste 2j +2% | n.v.t. | veilig maar lage opbrengst nu |
| Trend op 8 ETF's (10-maands gemiddelde) | +5,0%, maxDD -9% | 0,82 | haalt de lat; vasthouden gaf +6,5% met -34% |
| Sectormomentum top 3 | gelijk aan SPY | -0,04 vs SPY | niets |
| SPY alleen 's nachts | -17% na kosten | -1,41 | kosten |
| SPY maandwissel | +1,7% | 0,21 | niets |

## Lessen
- Eerst weekdag verschuiven en verdwenen munten toevoegen: dat halveerde de mooiste uitkomst.
- ETF-trend is een manier om dalingen te beperken, geen winstmachine.
- Niet getest: marketmaking (vraagt orderboekdata), optiestrategieën, beurs-arbitrage op seconden.
