# Insider-vlaggen: wat ging er mis en wat leren we (logboek)

Joris 2026-12-02: "leren we nog iets van die openingen en sluitingen, met name de failures,
documenteren we die?" Dit is dat logboek. Per les: het geval, wat het leert, en wat er in de code
veranderd is. De ruwe data staat in `data/hl_insider.jsonl` en `data/pm_insider.jsonl`
(FLAG / FOLLOW / OUTCOME). Elke vrijdag zet het weekoverzicht op Telegram de cijfers
(`hl_insider.weekly_lines()` + `pm_chain_insider.weekly_summary()`).

## Stand Hyperliquid, 30/11 – 2/12 (22 vlaggen)

- Na 24u de goede kant op: **4 van 11**, gemiddeld ≈ −3%. De grootste: ANT-short −13,6%,
  XTEN-long −17%.
- Gesloten met bekend resultaat: 4, waarvan 3 verlies (SNDK −$17,4k, BE −$9,1k, BE −$5,8k),
  1 winst (SNXX +$590).
- 12 van de 22 wallets kregen hun geld van dezelfde dienst `0x6b9e…` (583 ontvangers, een
  exchange of app). Nog 4 via `0xf70d…`.
- Tot nu toe **geen enkele vlag die op voorkennis lijkt.**

## Lessen

| Datum | Geval | Les | Gedaan |
|---|---|---|---|
| 1/12 | ADA $262k long, XTEN | Crypto op de hoofdbeurs: één speler verandert de prijs niet (ADA), en voorkennis is er zeldzaam. | Geen Telegram voor main-dex-crypto. |
| 1/12 | SNDK short + SNXX long, zelfde wallet | Een **spread** (short het ene, long een verwant aandeel) is geen insider-gok. Samen −$16,8k. | Nog niets; hedge-herkenning staat als voorstel open. |
| 1/12, 2/12 | BE long $142k en $93k | **Kleine storting ($12-16k) met 8-10x hefboom** = gokker. Binnen 30-75 minuten alles kwijt. Een insider zet geen hele inzet in om op een spike te springen. | Voorstel: Telegram pas vanaf een storting van ≥$50k (nog niet beslist). |
| 2/12 | EUR short $1,3M, JPY, Brent | **Macro-markten** (FX, indexen, rentes, grondstoffen) zijn te groot om te beïnvloeden en er is geen bedrijfsgeheim. | Geen Telegram voor `MACRO` in `hl_insider.py`. |
| 30/11 | ANT short $30M | Grote, vroege inzet maar 24u later −13,6% (account van $6M naar $2,3M). Ook een walvis met een verhaal kan gewoon fout zitten. | Blijft gevolgd (liquidatie op $122,8). |
| 2/12 | Eén wallet ($5M gestort, 0 dagen oud) shortte avond AAOI, BB, IREN, NBIS, SOXL, PURRDAT: ~$2,8M, 10x | Een **mandje** shorts op AI/datacenter-aandelen is een sectorvisie of hedge, geen bedrijfsgeheim. Gaf 5 losse meldingen. | Max 1 Telegram per wallet per 24u; de rest alleen in het journal. |
| 1/12 | Polymarket: Roma, Glucksmann 2027, Clarity Act $27, Elon-tweets | Sport, verre longshots, loterijtickets en kleine bedragen zijn ruis. | Uitsluitingen + PM live-Telegram uit; alleen vrijdag-overzicht. |

## Echt-geld-trades

| Datum | Trade | Resultaat | Les |
|---|---|---|---|
| 30/11 | Volg-trade xyz:MU short $5, 5x | open | De gevolgde wallet zit −$0,9k tot −$2,4k; geen voorkennis zichtbaar tot nu toe. |
| 2/12 | Listing-fade TRB short $11 + BTC long | open (sluit 3/12 05:02 UTC) | Geen pomp vóór de instap. De backtest zegt dat zulke listings nog steeds licht positief zijn (n=7, zie `listing-pump-fade.md`). Slippage 0,035% (backtest neemt 0,25% aan). |

| 3/12 | **Handmatige BTC-short (Joris) op NSA/post-quantum-nieuws**, $274 margin 10x @56.317 | **+$120,38** (trailing stop 2,5%, uit @53.758 na dieptepunt 52.404) | Eerste klap (05-08 UTC) gemist: het startschot was een tweet van de Cloudflare-CEO om 03:25 UTC, wij lezen X niet. Onze vlaggen (RSA-2048-YES 04:04, NET-long 05:25) zagen het wél maar niemand checkte het nieuws. Trailing stop pakte de liquidatie-cascade (09:40-09:55, ~$1B longs) en stapte uit bij de eerste opleving. Exit-Telegram ging verloren door een timeout → retry gebouwd. |

Nieuwe lessen hier bijschrijven als een vlag of trade afloopt, met wat er in de code veranderde.

| 3/12 | **2e handmatige BTC-short** op de melding "BTC < $52k", $200 margin 10x @51.608 | **−$30,75** (stop 2,5% geraakt na 4 min, uit @52.355) | Na −14% op één dag niet op de doorbraak zelf instappen: de bodem (51.072) lag 1% lager en de opleving kwam meteen. Volgende keer: wachten op een opleving en die shorten, stop 3,5-4%. Dagtotaal handmatig: +$89,63. |

## Lek-check post-quantum-nieuws (2026-12-03)

Vraag van Joris: BTC daalt al 1,5 maand (≈$87k half oktober → $53k), lekte het ECC-nieuws eerder uit?
- Polymarket "Quantum breaks Bitcoin by Dec 31, 2026": de prijs ging van 0,6% (half okt) naar 1,6-2,1% (31/10-25/11),
  maar dat waren trades van **$0,70 tot $10** (totaal volume $3,7k sinds april). Geen signaal. De RSA-2048-markten
  bestaan pas sinds 1/12 (dag vóór het NSA-advies; Musk had eerder een RSA-gerucht gedeeld).
- On-chain (nieuwsberichten, eigen data niet bereikbaar: blockchair blokkeert ons IP, CoinMetrics-community heeft geen
  dormancy-metrics): november ~2.400 BTC uit slapende wallets (2010-2017), o.a. twee 2010-mining-rewards van 50 BTC
  op 13/11 (P2PK = publieke sleutel zichtbaar, precies de kwetsbare soort). Maar 2026 telt in totaal ~227k BTC uit
  pre-2019-wallets (≈19k/maand gemiddeld): november ligt eronder. Geen ongewone uittocht.
- Conclusie: geen aanwijzing van een lek; de daling sinds oktober past bij rente (Fed-hike, 10y >5%), Clarity Act,
  Binance-hack. Wel nuttig: een canary op Satoshi-adressen draait sinds 3/12 (`scripts/sentinel_watch.py`).
| 3/12 | **3e handmatige BTC-short** @52.039, $150 10x, stop 53.500, trail vanaf <51.000 | **−$43,56** (stop @53.503 om 14:11) | Bodem 51.016 lag $16 boven de trail-drempel (rond getal): kopers stonden op 51.000. Stop op rond getal 53.500, top 53.570. → Stops/drempels niet op ronde getallen (`_past_round` in `manual_trail.py`), al had dat hier niet gered. |
| 3/12 | **4e handmatige BTC-short** @52.673 (dalende toppen sinds 16:00), $150 10x, stop 54.180, trail 3% vanaf <52.100 | **−$6,25** (trail-stop @52.818 geraakt 20:11, uit @52.845; daarna nog naar 54.638) | Trail zette het risico van −$43 naar −$6. |

**Samenvatting 3/12 (Joris: "ik had na die eerste short moeten stoppen")**: totaal +$39,82. De eerste short ving de echte nieuwsklap (+$120). De drie volgende (−$80 samen) zaten in de choppy fase erna: de volatiliteit verdubbelde (oplevingen van 3-6% binnen het uur), dus elke stop die klein genoeg was voor $150-200 inzet werd geraakt. **Regel: één trade per nieuwsfeit.** Na de eerste grote beweging is de voorsprong weg; wie toch wil, moet de inzet halveren en de stop verdubbelen. Oude munten die verhuizen naar eigen nieuwe adressen (2.300 BTC op 3-4/12) bewogen de koers niet: verhuizen ≠ verkopen; pas instroom op een beurs telt.
