# Volatiliteitstriggers: meegaan of tegenin na een plotse beweging? (2026-12-08)

Joris 2026-12-08: *"wat ik zoek zijn triggers van volatility, in elke markt beschikbaar op hyperliquid (of andere), en daar snel op handelen"*. Script: `scripts/research/vol_trigger_bt.py` (deel 1, crypto). Deel 2 (HIP-3) staat in de sectie verderop.

## Opzet (vooraf vastgelegd, niets getuned)

- **Markten**: de 60 meest verhandelde munten op Hyperliquid. Data: Binance USDT-M futures 5-minutencandles (`data.binance.vision`), juni 2024 – november 2026. Hyperliquid zelf geeft maar ~17 dagen aan 5m-candles. 58 munten hadden data.
- **Trigger**: de koers beweegt in 15 minuten ≥ K× de normale 15-minutenschommeling van de munt (standaardafwijking over de 3 dagen ervoor, zonder look-ahead) én minstens 1%. K = 4 en K = 6. Per munt geldt een afkoeltijd van 4 uur.
- **Instap**: slot van de volgende 5m-candle, dus ~5 minuten na de trigger. Richting = de richting van de beweging.
- **Uitkomst**: "meegaan" na 15 minuten, 1 uur, 4 uur en 24 uur. "Tegenin" is het spiegelbeeld. Kosten 0,10% per trade (heen en terug). Voor alts ook het resultaat ten opzichte van BTC.
- **t-stat**: één waarneming per 15-minutenvenster. Een marktbrede golf met 30 munten telt dus één keer, niet 30 keer.
- **Periodes**: juni 2024 – augustus 2025 tegenover september 2025 – november 2026.

## Resultaat crypto: geen edge na kosten

K = 4: 26.268 triggers (~15 per munt per maand, 10.360 onafhankelijke vensters).

| Na | Meegaan (na kosten) | Tegenin (na kosten) | Bruto | t |
|---|---|---|---|---|
| 15 min | −0,10% | −0,10% | +0,00% | −0,8 |
| 1 uur | −0,11% | −0,09% | −0,01% | −1,3 |
| 4 uur | −0,05% | −0,15% | +0,05% | −0,8 |
| 24 uur | −0,09% | −0,11% | +0,01% | +0,8 |

Bruto is het **precies nul**: na een plotse beweging is de kans op doorzetten of terugveren gemiddeld 50/50. De kosten maken van beide richtingen een verlies. Bij K = 6 (8.115 triggers) is het hetzelfde beeld.

**Opgesplitst** (geen enkele groep haalt een betrouwbare edge):

| Groep | Wat je ziet | Houdt het stand in beide periodes? |
|---|---|---|
| BTC/ETH (n=1.119) | bruto ±0,05% | n.v.t., te klein |
| Solo-beweging vs. marktbrede golf | beide ≈ 0 | — |
| Volume ≥5× normaal vs. minder | beide ≈ 0 | — |
| **Stijgingen, 24u meegaan** | +0,35% bruto, t=2,1 | **nee**: periode 1 +0,90% (t=3,8), periode 2 −0,03%. Dat was het alt-seizoen van 2024-25 |
| **Dalingen, tegenin (kopen na de dip)** | 1u +0,10%, 4u +0,06% bruto (t=−2,2 / −3,0 voor meegaan) | **ja, qua teken**, in beide periodes. Maar ~0,1-0,2% bruto, dus **na kosten ≈ 0**. Mediaan 4u tegenin: +0,20% / +0,10% |

Het ene uitschieter-resultaat (K=6, 15 min, +0,21% bruto) komt volledig uit **de crash van 10 oktober 2025** (alts −70% in minuten en direct terug). Zonder de extreemste 1% is het −0,00%.

## Wat dit betekent

1. **Een prijsbeweging alleen is geen signaal.** Dat is hetzelfde als bij macro-BTC ("de prijssignatuur is een muntworp") en bij Wikipedia-pieken. Pas de **oorzaak** (nieuw nieuws, een listing, echte aanbodschok) scheidt.
2. **Snelheid is niet de edge.** Met ~5 minuten vertraging is het rendement al op. Sneller (seconden) is het terrein van market makers en HFT. Dat kunnen we niet testen met 5m-data en ook niet winnen met een klein account.
3. **De enige consistente richting is "kopen na een scherpe dip"**, maar te klein voor de kosten van Hyperliquid (taker ~0,045% per kant plus spread op alts). Het past wel bij eerdere vondsten (BTC veert terug na een crash, n=22) en bij de les van 3/12: niet shorten na de eerste grote daling.
4. **Wat wél werkt in onze eigen data zijn triggers mét oorzaak**: listing-pump-fade (+4,4%/keer, t=3,0, oorzaak = nieuwe beurs-listing) en de eerste klap op echt nieuw nieuws (3/12, n=1). De volatiliteitsscanner is dus nuttig als **filter dat ons laat kijken** ("er gebeurt iets in X, waarom?"), niet als automatische trade-trigger.

## Deel 2: HIP-3 (aandelen, indexen, grondstoffen op Hyperliquid)

Hyperliquid-15m-candles, 19 okt – 7 dec 2026 (~7 weken), 73 markten met >$2M dagvolume, zelfde trigger (één 15m-candle ≥4× normaal en ≥1%, afkoeltijd 4u). 1.845 triggers.

| Groep | 15 min | 1 uur | 4 uur | 24 uur (meegaan, bruto) |
|---|---|---|---|---|
| Alle HIP-3 | +0,05% | +0,10% | +0,01% | +0,10% (t=1,1) |
| Macro/grondstoffen (n=153) | +0,09% | +0,17% | +0,10% | −0,01% |
| Aandelen/pre-IPO (n=1.692) | +0,05% | +0,09% | −0,00% | +0,11% |
| Stijgingen | −0,03% | −0,04% | −0,14% | −0,56% |
| **Dalingen** | +0,15% | +0,24% | +0,16% | **+0,81% (t=2,4)** |

Ook hier ≈ 0 na kosten, behalve "meegaan na een scherpe daling, 24u" in aandelen. Dat is **regime, geen edge**: de 7 weken vallen samen met de AI-/chipverkoop (NVDA −13%, geheugenaandelen, NBIS, CXMT, KIOXIA bovenaan de lijst), dus elke daling liep door. Bovendien telt hetzelfde aandeel soms dubbel (xyz:NBIS en io:NBIS op twee beurzen). Te kort en te eenzijdig om op te bouwen; in crypto gaf dezelfde vraag over 2,5 jaar juist het omgekeerde teken.

## Besluit

Geen automatische trade op volatiliteit alleen. Mogelijke vervolgstap (niet gebouwd, wacht op Joris): een **volatiliteitsscanner als alert**: "X beweegt 6× normaal, geen nieuws gevonden / wel nieuws: <kop>", zodat de oorzaak beoordeeld kan worden. Data-bronnen bestaan al (HL-websocket in `hl_insider.py`, `hl_big_trades`, X-monitor, sentinel).
