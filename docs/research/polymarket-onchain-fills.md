# Polymarket trades direct van Polygon lezen

*2026-12-01. Status: **gebouwd en live** als `backend/pm_chain_insider.py` (alerts only). De oude Polymarket-jobs blijven uit (`polymarket_jobs_enabled=False`).*

## Waarom

De oude Polymarket-detector (`scan_for_suspicious_activity`) vroeg elke 5 minuten de laatste ~500 trades op via de Data API. Alles wat daartussen viel, zag hij nooit. Joris merkte dat al eerder: "bij Polymarket misten we er uiteindelijk heel veel omdat de api maar x aantal trades teruggaf".

Elke Polymarket-trade wordt op de Polygon-blockchain afgerekend. Als we die chain lezen, zien we **elke** fill, met de wallets van koper en verkoper. Dat is het Hyperliquid-model (push, alles), maar dan op Polygon.

## Contracten (eind 2026)

De oude exchange-contracten (`0x4bFb41d5…` CTF Exchange en `0xC5d563A3…` NegRisk) zijn **leeg**: 0 fills. Polymarket is overgestapt op nieuwe contracten met een nieuw event-formaat. Die heb ik gevonden via `transaction_hash` uit de Data API v2 en de receipt van die transactie. De ABI staat op Sourcify (`sourcify.dev/server/v2/contract/137/<adres>?fields=abi`).

| Contract | Adres | Aandeel in fills (1 min sample) |
|---|---|---|
| Exchange 1 | `0xe111180000d2663c0091e4f400237545b87b996b` | ~87% |
| Exchange 2 | `0xe3333700ca9d93003f00f0f71f8515005f6c00aa` | ~8% |
| Exchange 3 | `0xe2222d279d744050d28e00520010520000310f59` | ~5% |
| Conditional Tokens (ERC-1155) | `0x4d97dcd97ec945f40cf65f87097ace5ea0476045` | — |

Welke exchange voor welke markttype (gewoon / neg-risk / …) dient, is niet uitgezocht. Voor detectie maakt het niet uit: we filteren op het event, niet op het adres.

## Het event

```
OrderFilled(bytes32 indexed orderHash, address indexed maker, address indexed taker,
            uint8 side, uint256 tokenId, uint256 makerAmountFilled, uint256 takerAmountFilled,
            uint256 fee, bytes32 builder, bytes32 metadata)
topic0 = 0xd543adfd945773f1a62f74f0ee55a5e3b9b1a28262980ba90b1a89f2ea84d8ee
```

- `side` 0 = BUY: de maker betaalt `makerAmountFilled` USDC (6 decimalen) en krijgt `takerAmountFilled` shares. Bij 1 = SELL is het andersom. Prijs = USDC / shares.
- `maker` is de proxy-wallet van degene met de limietorder. `taker` is de wallet van de taker-order.
- **Valkuil, dubbel tellen:** per match staat er ook een `OrderFilled` voor de taker-order zelf, met `taker` = het exchange-contract. Sla die over (`topics[3]` == contractadres). Dan telt elke fill één keer: maker plus taker-wallet. Daarnaast is er `OrdersMatched`, een samenvatting per taker-order.
- `builder` ≠ 0 betekent dat de order via een app of frontend met builder-code liep. Dat is te vergelijken met de `builderFee` op Hyperliquid: een app-gebruiker, geen eigen bot.

## Bron (node)

- `polygon.drpc.org` (gratis, publiek): `eth_getLogs` op alleen topic0, zonder adres. Dat werkt over ~20-30 blokken per call.
- `polygon-bor-rpc.publicnode.com`: eist een adres. Dat kan met een lijst van de drie exchanges en dient als fallback.
- `polygon-rpc.com`: weigert.
- Voor productie: een gratis account bij Alchemy of QuickNode, met websocket `eth_subscribe("logs")`. Dan worden fills naar ons geduwd en hoeven we niet te pollen.

## Ontwerp, als we het ooit bouwen

1. **Stream:** logs-abonnement op topic0 voor de drie exchanges. Bij het herverbinden het laatst verwerkte blok onthouden en met `eth_getLogs` bijvullen. Dan geen gaten meer.
2. **Markt:** token-id → markt/uitkomst één keer opzoeken via gamma (`/markets?clob_token_ids=`) en cachen. Dat lost ook de ~40k gamma-429's per uur van de oude detector op.
3. **Wallet-leeftijd:** de eerste collateral-transfer of het aanmaken van de proxy-wallet opzoeken, alleen voor kandidaten.
4. **Kandidaat:** zelfde idee als `hl_insider.py`: netto inzet per wallet per markt in een venster, verse wallet, weinig markten. Daarna de bestaande `detectors.py`-score (extreme koers, grootte, timing).
5. **Eerst testen op bekende gevallen** (memory `feedback_test_specific_claims.md`): de KPMG-wallets (`data/sharp_wallets.json`) en de Paris-weer-gok moeten terugkomen voordat er iets aan gaat.

## Meeluister-test

Script: scratchpad `pm_chain_listen.py` (draait in de container met httpx). Het luistert één uur en neemt elke 5 minuten een sample van 500 trades uit de Data API, zoals de oude detector deed. Resultaten: zie hieronder.

### Resultaat 2026-12-01, 03:00-04:20 UTC (80 min, 0 fouten)

| | |
|---|---|
| Fills op de chain | **68.262** (~850/min), in 40.074 transacties |
| Volume (USDC-kant, maker-fills) | ~$2,0M. Dit is een ondergrens: de dubbel-tel-filter laat de taker-kant weg, en mint/merge-matches zijn niet apart geteld. |
| Unieke wallets | 7.959 |
| Mediaan fill | $3,25. Builder-code (app) bij 6,6%. |
| Per contract | e111 81% · e222 11% · e333 9% |
| Data API: 500 laatste trades | beslaan maar **~39 seconden** |
| Wat de oude aanpak zag (1 sample per 5 min) | **14%** van alle transacties · 11% van die ≥$1k (n=246) · 29% van die ≥$10k (n=28) |

Conclusie: de oude detector zag ongeveer 1 op 7 trades, ook bij de grote. Met de chain zien we alles, met een gratis node, zonder fouten.

Grootste inzetten van het uur: NBA-player-props en wedstrijden (Celtics/Pelicans-Kings). Vier wallets kochten samen ~$170k op "Derrick White: Rebounds O/U 1.5". Dat is wedstrijdavond in de VS. Of dat market makers of geïnformeerde gokkers zijn, is niet onderzocht.


## Backtest van de regel op bekende gevallen (2026-12-01)

Regel: BUY ≥$5k binnen 6u (of longshot ≤5c, ≥5.000 shares, ≥$50) op één uitkomst, wallet ≤7 dagen oud, ≤5 markten, geschiedenis niet afgekapt. Data: Data API v2 `trades?condition_id=` en `activity?user=`. "Nieuws" = eerste YES-trade ≥95c.

| Markt | Kopers ≥ drempel in 72u vóór nieuws | Gevlagd | Wie |
|---|---|---|---|
| Maduro out by Jan 31, 2026 (nieuws 3/1 09:23 UTC) | 26 | 3 | **`0x31a56e9e…`** (de bekende, 5,8d, 4 Venezuela-markten, gem. 7c, $31k) **33u vooraf**; `0x6baf05d1…` (0d, $10k @ 11c, 5,7u vooraf); `0xa72db174…` (0d, $5,8k @ 7c, 11,7u vooraf) |
| US strikes Iran by Mar 31, 2026 (nieuws 28/2 06:37 UTC) | 21 | 1 | `0xb2cdc1b9…` (0,5d, 2 markten, $6,8k @ 74c, 0,7u vooraf) |

- Met "≤3 markten" (zoals op Hyperliquid) zou `0x31a5` gemist zijn, daarom ≤5.
- De zes verse "Iran by Feb 28"-wallets uit het nieuws zaten in een andere markt; niet apart getest.
- **Paris-weer (april):** wél een echt geval: Météo-France diende klacht in over manipulatie van de sensor op Charles de Gaulle (FT, 22/4). De wallets strooiden daarnaast kleine longshots over tientallen weermarkten (Busan, Londen, Madrid, …), dus de verse-wallet-regel mist ze. Daarom een tweede patroon **`concentrated_longshot`**: een longshot (≥5.000 shares, ≤5c, ≥$20) die ≥5× zo groot is als de mediane andere positie van de wallet. `0xf1faf3f6…`: Paris 21°C 6/4 = 63× de mediaan, Paris 22°C 15/4 = 19×. Ruis onbekend → voorlopig alleen journal + pagina, geen Telegram.
- **KPMG-wallets:** terugkerende wallets met kleine inzetten op earnings-markten; past niet in "verse wallet". Dat patroon zat in `sharp_follow.py` (paper), dat nu uit staat met de andere Polymarket-jobs.
- Ruis: in het meeluister-uur waren er 6 niet-sport-kandidaten boven de drempel, geen enkele vers.
