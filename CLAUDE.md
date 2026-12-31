# Polymarket Insider Detector + AI Trading Bot — Project Briefing

> **Purpose of this file**: complete onboarding briefing for a Claude session working on this repo, so a fresh session has the same context as one that's been around for months. Read this first.

---

## What this project is

> **Besluit 2026-09-17 — GEEN echt geld** (per Joris, na 3 weken paper: earnings-gap −1.2/−1.4/−3.0% per tranche in rente-schrik-regime, macro-BTC/olie nog geen echt event). Alles blijft paper/alert-only. Promotie-criteria naar live: **earnings-gap (gap-momentum)** pas bij n≥20-30 *onafhankelijke episodes* (telling aangescherpt 2026-10-03) én live-gemiddelde in de buurt van backtest; **macro-BTC** pas na 1-2 correct gespeelde échte monetary_liquidity-events op paper; **olie** heeft geen bot (sentinel-alerts only). Geen van deze drempels mag door een sessie versoepeld worden zonder expliciete vraag van Joris.

> **Status 2026-09-03 — Polymarket-trading is gestopt** (per Joris: "polymarket agent is volledig irrelevant, polymarket doen we niet meer"). De agent blijft `frozen`, detector + dashboards draaien passief door. Actieve focus: **macro-BTC paper trader** (`macro_btc.py`), **earnings-gap alerts** (`earnings_gap.py`, stocks) en het crypto board. Werkprincipe voor alle bots: *good judgement is historical knowledge* — precedent zoeken vóór de trade, thesis vastleggen bij entry, post-mortem + les bij exit (zie judgement-loop in `docs/research/macro-event-btc-bot.md`).

A real-time surveillance system + autonomous AI trading bot for Polymarket. Two purposes (in this order, per `docs/trading-philosophy.md`):

1. **Entertainment + content** — daily stories worth sharing on social (Telegram firehose).
2. **Edge** — systematic detection + AI agent makes money, or at least doesn't lose much. Small account, real money, real risk.

Lives in three "boards" with separate dashboards and playbooks:

| Board | Path | Mode | Channel | Playbook |
| ----- | ---- | ---- | ------- | -------- |
| 🎯 Polymarket | `/agent` | Autonomous, $100 cap | Telegram | `docs/polymarket-strategies.md` |
| 📈 Stocks | `/stocks` | Manual exec | Email (disabled May 2026) | `docs/stocks-strategies.md` |
| ₿ Crypto | `/crypto` | Manual exec | Dashboard only | `docs/crypto-strategies.md` |

Polymarket agent runs three **books**: Core ($5-10), Asymmetric/longshot ($1-2 at ≤3c), Moonshot floor. Strategies 1-7 in `docs/polymarket-strategies.md`.

---

## Genomen beslissingen — niet opnieuw voorstellen zonder nieuwe data

Er werken twee Claude-sessies aan dit project (Mac + VPS). Lees deze lijst vóór je een "fix" voorstelt; elke regel is met een backtest onderbouwd. Wil je er een terugdraaien: kom met nieuwe data, niet met dezelfde redenering.

| Datum | Beslissing | Waarom (bewijs) | Waar |
|---|---|---|---|
| 2026-12-31 | **Papier: grote gok van een gloednieuw Polymarket-account volgen met $100** (Joris: "keer op keer missen wij die insider trading signalen" → "ok bouwen"). Account ≤1 dag oud zet ≥$5k in 6u op één uitkomst, gem. ≤35c, geen sport/crypto/weer/verkiezingen → $100 op dezelfde uitkomst door het echte orderboek, vasthouden tot afrekening. Eigen controle naast de vlaggen, want die ontdubbelen: nuttyosprey (Cuba) werd bij $500 gelogd, de groei naar $5k bleef onzichtbaar. Geen orders, geen losse Telegram, regel in het vrijdagoverzicht. Telt per **gebeurtenis**; oordeel pas na ≥20 afgerekende gebeurtenissen, door Joris. **Geen alarm op een toeloop van nieuwe accounts** en niet op kleinere verse gokken. | 1.951 markten met einddatum in 2026 (≥$200k volume), instap na het signaal + 1c, per gebeurtenis: toeloop (≥40 nieuwe kopers/24u, ≥5× normaal, ≥20 nieuwe accounts) n=78, 9 gewonnen, −41%, zonder Iran 2/57; vers ≥$1k n=1.734 −4%; vers ≥$5k n=251 in 47 gebeurtenissen +38%, zonder de beste +4%, 11/47 positief = dun. Cuba 26/12 05:19 UTC was als toeloop zichtbaar op ~19c (19 nieuwe accounts, net onder de grens), maar dezelfde golf was er bij Khamenei-januari (688) en Musk-Ryanair (107): verloren. | `backend/pm_fresh_paper.py`, `backend/pm_chain_insider.py` `_big_fresh()`, `/api/pm-fresh-paper/status`, `scripts/pm_surge_bt/` |
| 2026-12-29 | **Geen bot voor kortetermijn-momentum op springende aandelen** (Joris over GoPro: "profiteren van die swings", "tijdens de sprong zelf"). Ook niet op papier. Nieuwsgedreven trades blijven via de event-trader (`rumor_move`, papier). | Alle ~5.800 Amerikaanse aandelen, 5-min-koersen 13/10-28/12/2026, instap zodra +20% bij ≥$10M omzet en ≥2× normaal dagvolume, n=793 over 53 dagen: bruto 30 min −1,9%, 60 min −1,8%, tot slot −2,8%, meeschuivende stop 5% −0,3%, 10% −0,5%; netto (1% kosten) per dag −1,3% tot −4,1%, alle t≤−3,4. Bij +30%/+50% slechter; beide helften negatief. Dag erna instappen (76 meme-namen 2020-26, n=255): −2,9% tot slot. Eigen koersalarmen meegaan: 1u 0,0%, 24u −1,5%. Alleen 2,5 maand intraday; shorten niet getest op leenkosten. | `scripts/momentum_bt/` |
| 2026-12-27 | **Papier: elk clusteralarm volgen met $100** (Joris: "Ok"). Bij elk CLUSTER-event (ook boven de Telegram-limiet) $100 verdeeld over de uitkomsten die de wallets kochten, naar rato van hun dollars; instap door het echte orderboek (≤35c, incl. fee), exit bij afrekening of na 30 dagen op de biedprijzen; waarde na 24u/72u alleen ter info. Geen orders, geen losse Telegram, regel in het vrijdagoverzicht. Echt geld pas na ≥20 live-alarmen en alleen door Joris. | Twee gevallen vooraf (Satoshi 5/12, Cuba 23/12) staan apart als BACKFILL en tellen niet mee. ~2 alarmen per maand: 20 duurt waarschijnlijk maanden. | `backend/pm_cluster_paper.py`, `data/pm_cluster_paper.jsonl`, `/api/pm-cluster-paper/status` |
| 2026-12-27 | **Clusteralarm op Polymarket naar Telegram** (Joris: "DIT zijn de dingen die we moeten proberen identificeren: waarom gingen hier geen alarmbellen af"). ≥2 verse wallets, zelfde thema (eigennaam in de vraag), kant gekocht ≤35c, eerste vlaggen ≤60 min uit elkaar, elk ≥$500 en samen ≥$5k; aankopen 5 min na de vlag opnieuw opgehaald. Max 2/dag, 48u stil per thema, Fed uitgesloten; ook als één trigger naar de sentinel. Daarnaast tijdelijke `cuba_watch.py` (max 3/dag, tot 1/2/2027; zelfde dag verlengd en verbreed naar latere einddatums: aanval/invasie bij 30% en 50%, plus sprong ≥15 punten in 24u op aanval, invasie, arrestatie Díaz-Canel en val regime). **Geen automatische volg-trade** op proxies: geen goede Cuba-proxy op HL. | Cuba 23/12: twee nieuwe wallets, 8 min uit elkaar, samen $9,8k; elk apart onder de grens van $25k, eerste gelogd als $500, sentinel wuifde ze los weg. Terugblik 1-27/12: 2 alarmen (Satoshi 5/12, daarna van ~32c naar ~5c = fout; Cuba 23/12). Regel gekozen ná Cuba = geen bewijs. Er was op 23/12 al nieuws over aanvalsplannen (Semafor 11:37), dus voorkennis is onbewezen. | `backend/pm_chain_insider.py` `_cluster_check()`, `scripts/cuba_watch.py`, `docs/research/cuba-proxies.md` |
| 2026-12-26 | **Geen bot op de prijsweddenschappen van Hyperliquid (HIP-4)** (Joris: "onderzoeken maar", naar de Indiase optietrade van Jane Street). | Tegen echte opties (Deribit, SPY, GLD, USO) scheelt JA −7 tot +3 cent: eerder te goedkoop dan te duur, binnen de meetfout. Diepte op de beste prijs $1-$150. Koershistorie van afgerekende weddenschappen is weg, dus geen eerlijke backtest. | `docs/research/hip4-outcome-pricing.md`, `scripts/hip4_scan/` |
| 2026-12-26 | **Papier: marktmaker op 10 dunne HIP-3-markten** (Joris: "denk als Jane Street" → "ok bouwen maar"). Quote $50 per kant, max $200 per markt, twee varianten: vooraan (1 tick beter, optimistisch) en achteraan (op beste prijs, pessimistisch); fill alleen als er dóór onze prijs wordt gehandeld, quote telt pas na 1 s, voorraad >4u gaat tegen marktprijs dicht. Geen orders, geen losse Telegram, regel in het vrijdagoverzicht. Vaste lat na 14 volle dagen: vooraan positief met t≥2 over dagen én zonder beste markt positief én achteraan niet negatief; anders stoppen. Echt geld alleen als Joris beslist. | Tape 18-25/12: makers houden op WULF/SMCI/COHR/TCNT/BVIV 21-56 bps over na 5 min, op grote markten ~0. Markten achteraf gekozen uit 207, middenprijs geschat. Prijsgaten en funding-verschillen HL-Binance: na kosten niets. | `backend/mm_paper.py`, `/api/mm-paper/status`, `docs/research/relative-value-scan.md` |
| 2026-12-25 | **Listing-fade niet opschalen op de oude backtest; geen bots voor delistings, Binance-listings, funding carry, crypto-momentum/trend, sectormomentum of overnacht-SPY** (Joris: "alle bekende strategieën die bij grote jongens werken"). Uitgangspunt: zoeken waar het voor de grote huizen te klein is. | Upbit-fade met alle munten n=177 +1,0% (t=0,9), 2023 +5,7% → 2026 −1,3%; oude +4,4% keek alleen naar munten die nu op HL staan. Funding carry Sharpe 1,02 bleek weekdag-geluk: gespreid 0,57, HL punt-in-tijd 0,59 (t=1,1). Alleen trend op 8 ETF's haalt de lat (Sharpe 0,82, maxDD −9% vs −34%), als demper, niet als winstmachine. | `docs/research/small-niche-and-classic-strategies.md`, `scripts/niche_bt/` |
| 2026-12-24 | **Geen papieren `policy_shock`-klasse en geen wettenvolger** (Joris: "MATCH Act-reacties hadden we moeten zien aankomen" → backtest "ja graag doen"). | 23 beleidsgebeurtenissen 2019-25 (12 exportregels, 4 Chinese tegenmaatregelen, 7 sectorwetten: Biosecure, IRA, GENIUS, OBBBA-solar), excess in de verwachte richting vs QQQ/SPY/HSI: reactiedag +5,9% (t=3,2, 86% raak), daarna niets: d+1 +0,2%, d+5 +0,2% (t=0,1), d+10 −2,4%. Vijf dagen vóór (geplande stemmingen) −0,1%. Tweede stemming = vaak sell the news (GENIUS-Huis: d+10 −24%). De beweging zit volledig in de eerste uren; wie na het nieuws instapt haalt niets, net als bij de koersalarmen. MATCH Act 20-22/12: AMAT −8%, ASML −5,5%, ZHIPU −15%. | `scripts/policy_event_bt.py` |
| 2026-12-18 | **Overtuigingsscore op HL-meldingen** (Joris: "cluster + hefboomlabel, ja doen" en "een expertise / confidence score"). Score 0-8: hefboom (≤1,5× +3, ≤3× +2, ≤5× +1, >10× −2), grootte (≥$1M +2, ≥$250k +1), cluster (andere verse wallets zelfde markt+kant ≤48u: 1 → +2, ≥2 → +3). Telegram toont 🔁 cluster-regel en 🎯 score met hefboomlabel; uitvoering (aantal fills, % limietorders) wordt getoond en gelogd maar telt niet mee tot getest. Geen extra berichten, filter ongewijzigd. Papier-lane splitst score ≥4 vs 0-3. | Terugblik 136 vlaggen (72u): score 0-3 n=121 +0,8%, 50% raak; score ≥4 n=15 +3,9%, 80% raak. Onderdelen gekozen ná het zien van EWY (3 verse wallets, ~$1M, 0,6-2× → EWY −14,5%) = geen bewijs. | `backend/hl_insider.py` `_confidence()`, `backend/hl_follow_paper.py` |
| 2026-12-18 | **Papier: HL-insidervlaggen volgen + volledige HIP-3-tape** (Joris: "actiever naar insider trades op HL zoeken" → "ok doen"). Elke naar Telegram gestuurde vlag → papieren positie in de richting van de wallet op de vlagprijs, $1k, exit na 72u op de mark; 0,1% kosten per kant + echte funding. Vlaggen van vóór 18/12 eenmalig als BACKFILL (exit = gelogde 72u-prijs). Vrijdagoverzicht-regel, geen Telegram. Daarnaast schrijft `hl_insider` elke HIP-3-trade met beide wallets naar `data/hl_tape/<dag>.jsonl.gz` om achteraf te zien wie vóór grote bewegingen al positie had (volgende stap: herhaal-winnaars zoeken, venster vóór cijfers). Promotie pas na ~20 onafhankelijke live-episodes, door Joris. | Verstuurde vlaggen 30/11-15/12: 72u +3,8% in de richting van de wallet, 74% raak (n=27, t=2,5), maar per onafhankelijke episode (zelfde wallet ≤24u of zelfde coin+kant ≤72u) netto na kosten/funding **+1,3%, mediaan +0,6%, 13/21 positief, t=0,8**: gedragen door één AI-mandwallet (5 vlaggen) en EWY (3 vlaggen; shorts betaalden ~5% funding in 72u). Hefboom >3×: +0,1%. | `backend/hl_follow_paper.py`, `data/hl_follow_paper.jsonl`, `backend/hl_insider.py` (tape) |
| 2026-12-16 | **HL-vlag met tegenpositie = paarhandel, geen Telegram** (Joris: "ok" op hedge-pair-detectie). Bij een vlag kijkt de detector naar alle posities van de wallet (ook op andere dexes); tegengestelde posities op niet-macro-markten ≥50% van de gevlagde positie → `hedge` in het journal, geen Telegram (ook niet bij ≥$1M). Index/FX-poten (XYZ100, SP500, ...) tellen niet: dat is een beta-hedge, de aandelengok kan nog voorkennis zijn. | 16/12 xyz:SKHY: verse wallet "short $668k" was ook long $709k xyz:SKHX (andere SK Hynix-notering), ratio 0,99 = spread tussen twee noteringen. | `backend/hl_insider.py` `_hedge()` |
| 2026-12-15 | **Papier: angst verkopen via SVXY** (Joris: "wedden op stabiliteit" → "ok, doen"). Op de VS-slotkoers: VIX in de hoogste 20% van de vorige 750 handelsdagen en niets open → papieren long SVXY (−0,5× VIX-futures), exit na 20 handelsdagen; slechtste slot tijdens de houdtijd en SPY ernaast gelogd. Eén episode tegelijk. Geen Telegram, regel in het vrijdagoverzicht. Echt geld (SVXY via IBKR, max verlies = inzet) alleen als Joris beslist. | VIX > echte vol 21d erna in 77-86% van de dagen 2006-26 (ook bij hoge VIX: 25 vs 20,5). SVXY sinds 2018 bij VIX top-20%: d20 gem. +2,9%, mediaan +5,2%, 69% positief, slechtste −48%; hele periode +115% met −62% drawdown, feb-mrt 2020 −58%. | `backend/vol_premium.py`, `data/vol_premium.jsonl` |
| 2026-12-15 | **Geen trade op de sentimentmeter** (Joris: "kunnen we niets met dat maandsentiment momentum?"). De pagina `/sentiment` blijft een thermometer. | Toestand "maand omlaag + nerveus" 2005-26, 8 markten, eerste dag per episode: geen doorzakken; d20 erna overal licht positief (QQQ +2,7% n=27 t=1,7; SPY +1,7%; BTC +13,9% n=17 t=2,8 maar gedragen door 2017/2020/2021, sinds 2022 gem. ~+2,7%). "Omhoog" ≈ basislijn. 16 tests, niets robuust: shorten op momentum is de verkeerde kant, kopen geeft hooguit een kleine, regime-afhankelijke rebound (zoals dip-kopen). | `backend/sentiment.py` |
| 2026-12-15 | **Koersalarmen strenger + CMG-grill-tracker** (Joris: "waarom zoveel tg berichten", "bouwen maar"). Koersalarm: één bericht per onderliggend (xyz:EWY = io:EWY, ANTH = ANT), cooldown per onderliggend, uitbreiding pas na 30 min, dagmax 5 (was 10), voorbij het max alleen z≥20 (was 12). Chipotle: dagelijkse host-cron 13:00 UTC logt Reddit/X/Google Trends/app-rank/Wikipedia/nieuws, geen Telegram, regel in vrijdagoverzicht tot half feb 2027. | 14-15/12: 17 koersalarmen in 24u, 12 met z≥12; EWY 4 berichten in 30 min, SNDK/ANT dubbel per dex. CMG: Reddit-golf vs Q4-cijfers pas begin feb. | `backend/move_alert.py`, `scripts/cmg_tracker.py`, `data/cmg_tracker.jsonl` |
| 2026-12-14 | **Geen regel op de Nasdaq-100-herschikking** (Joris: "test die herschikking maar"). | Jaarlijkse herschikking 2012-25 (lijsten via Nasdaq-persberichten; overgenomen/failliete namen ontbreken), excess vs QQQ: verwijderd n=58 → dag na aankondiging −0,55% (t=−1,7), tot ingang +0,9%, d5 na ingang 0,0%; toegevoegd n=64 → d5 na ingang −0,95% (t=−1,9; 2019-25 −1,7%, n=34). Niets met t≥2; het oude index-effect wordt vooraf weggearbitreerd. | dit bestand |
| 2026-12-13 | **Papier: dip kopen na een 3σ-daling** (Joris: "ok bouwen maar"). 10 markten (QQQ, SPY, SMH, Kospi, EWY, Nikkei, Taiex, NVDA, MU, AMD); daling ≥3× de 60-daagse dag-std → papieren long op de slotkoers, exit na 5 handelsdagen; HL-mark bij detectie gelogd. Geen Telegram, regel in het vrijdagoverzicht. Promotie pas na ~20 onafhankelijke episodes, door Joris. | Backtest 2010-26 n=307: d1/d5 ≈ 0 (geen edge); alleen 2025-26 n=47: d5 +2,0%, 61% raak, t=2,3 = regime-afhankelijk, zoals gap-momentum dat live faalde. | `backend/dip_buy.py`, `data/dip_buy.jsonl` |
| 2026-12-11 | **Telegram weer rustig** (Joris: "op een week tijd ... terug een dump"). Tweets (account + viraal) pas naar Telegram bij score ≥8 (7 triggert alleen de sentinel); NATGAS-koersalarm pas bij 9× normaal; vrijdag-weekoverzicht = 5 regels met een oordeel per lane, details op de dashboards. Nieuwe Telegram-stromen alleen met Joris, en dan met een cap. | 11/12: score-7-tweets gaven 2-5 berichten/dag (Poetin-bestand in woorden, Cloudflare PQC-advies), het weekoverzicht was ~40 regels zonder conclusie, NATGAS z=6,8 was weermodel-ruis. | `backend/x_monitor.py`, `backend/move_alert.py`, `backend/pm_chain_insider.py` `weekly_summary()` |
| 2026-12-09 | **Move alerts + papieren `rumor_move`** (Joris: "ik wil dit soort drops niet missen", "buy the rumor, sell the news, ik wil dit doen"). Elke minuut: liquide HIP-3-markten + BTC/ETH; beweging ≥6× normaal (aandelen t.o.v. XYZ100, strenger tijdens Amerikaanse beursuren) → Telegram met top-tweets op X en nieuwskoppen + sentinel-trigger. Sentinel opent bij een onbevestigd gerucht een papieren `rumor_move` en sluit die bij bevestiging/ontkenning (`event_trader close <id>`). X-monitor zoekt ook virale bedrijfsproblemen (hack/outage/fraud, ≥2000 likes) bij alle accounts. | NET 8/12: −9% na sluiting op "Cloudflare hacked." (@andyyy 22:15 UTC), volledig gemist. Kalibratie 50 dagen: ~5/dag. | `backend/move_alert.py`, `backend/x_monitor.py`, `backend/event_trader.py`, `scripts/sentinel.md`, `docs/research/move-alerts.md` |
| 2026-12-09 | **Gap-momentum: Telegram uit, papier draait door** (Joris: "akkoord"). Scan, journal en tranche-afrekening blijven; geen alerts of resultaatberichten meer. Terug aan = `earnings_gap_telegram=True`. | Live 9 afgeronde episodes vs QQQ: d1 +0,4%, d3 +0,3%, **d10 −3,8% (2/9 positief)** tegen backtest +2,6%; marktbrede gap-dagen gaven berichten van ~30 regels. | `backend/config.py`, `backend/earnings_gap.py` |
| 2026-12-08 | **Event-trader: nieuws met precedent → voorstel op Telegram → Joris antwoordt `JA <id>` → order op Hyperliquid** (Joris: "volatiliteit door events in de wereld die een duidelijke richting zullen veroorzaken", daarna "ok"). Live klassen (JA per trade nodig): `oil_sustained_disruption` (long BRENTOIL/CL, $100×5x, stop −6%, 10d) en `btc_monetary_liquidity` (long BTC, $100×3x, stop −5%, 10d). Papier: olie-aanbod-terug, crypto-veiligheidsschok, bedrijfsnieuws-cascade, andere grondstoffen. Grootte/stop/houdtijd vast per klasse in code; caps $150 marge, 5x, max 1 open, equity ≥$120; stop altijd op de beurs (anders direct dicht). `SLUIT <id>` sluit. Kill switch `EVENT_TRADER_LIVE=1`. Listing-fade ziet event-coins als handmatig. | Volatiliteit alleen: geen edge (crypto 2,5j, HIP-3 7 wkn, `volatility-triggers.md`). SEC-bedrijfsmeldingen: geen mechanische regel (`company-event-drift.md`). Alleen oorzaak-klassen met precedent: olie 5/5 +14%/10d, BTC-liquiditeit n=2 +10,8%. | `backend/event_trader.py`, `scripts/sentinel.md`, `data/event_trades.jsonl`, `/api/event-trader/status` |
| 2026-12-07 | **Grote gokken weer naar Telegram** (Joris: "ok doen"). HL: positie ≥ $1M op een HIP-3-markt (ook macro) altijd, los van storting/hefboom (`HUGE_TG_USD`; de $5,1M ANT-short op 10x viel weg). Polymarket: verse wallet ≥ $25k op één niet-sport-uitkomst, max 3/dag (`BIG_TG_USD`), ook met `TELEGRAM_LIVE=False`. Main-dex crypto blijft journal-only. | 4-7/12 gemist: ANT $5,1M short, PM $75,7k NEE Rusland-EU, $33k NEE Jensen. | `backend/hl_insider.py`, `backend/pm_chain_insider.py` |
| 2026-12-07 | **Edge scout, dagelijks 06:30 UTC** (Joris: "internet scannen naar nieuwe arbitrage strategieën ... dagelijks"). Headless Claude (cron als `app`, zelfde token als de sentinel) zoekt web + Reddit naar nieuwe, testbare edges die passen bij HL/IBKR/Binance/Polymarket en een klein budget; slaat bekende/afgewezen ideeën over. Journal `data/edge_ideas.jsonl`; Telegram alleen bij `test` + score ≥8 (max 1 per run), de rest in het vrijdag-weekoverzicht. Bouwt of tradet niets zelf. | Ideeën kwamen tot nu toe ad hoc (Reddit-links, tweets van Joris). | `scripts/edge_scout.sh`, `scripts/edge_scout.md`, log `/home/app/sentinel/edge_scout.log` |
| 2026-12-05 | **Papier: short hoogste funding op HL-aandelen** (Joris: "ok bouwen maar"). Elke maandag 00:10 UTC: top-derde van de 45 meest verhandelde xyz-aandelen op funding (7d) shorten tegen xyz:XYZ100, week erna afrekenen incl. funding; lijnen in het vrijdag-weekoverzicht. Geen orders. Promotie pas na ≥20 weken, door Joris. | Backtest 26 weken: hoogste derde −2,1%/week vs index, short incl. funding +2,4%/week, maar per-week t=1,5 en vooral één thema (geheugen/chips); funding ≥30%/j gaf niets. Leenkosten-idee valt af: HL noteert geen hard-to-borrow aandelen (IBKR-fees 0,3-1,5%). | `backend/funding_short.py`, `data/funding_short.jsonl`, `docs/research/hl-short-friction.md` |
| 2026-12-01 | **Polymarket insider-detector terug, nu direct van Polygon** (Joris: "laten we de polymarket insider bot terug opzetten, maar nba events zijn irrelevant"). Leest elke fill (`OrderFilled` van de 3 nieuwe exchange-contracten, ~850/min); vlag = BUY ≥$5k in 6u of longshot (≤5c, ≥5.000 shares, ≥$50) op één uitkomst, géén sport (`sportsMarketType`/`gameId`) of korte crypto-markt, wallet vers (≤7d, ≤5 markten, geschiedenis <1.000 acties). Telegram max 5/dag + bericht bij afrekening. | Oude API-polling zag ~14% van de trades (500 trades = 39s). Backtest: Maduro jan-2026 vindt `0x31a5…` 33u vóór het nieuws + 2 andere verse wallets; Iran-aanval feb-2026 1. Paris-CDG (sensor-manipulatie, april) mist die regel: de wallets strooiden longshots over tientallen weermarkten. Daarvoor een 2e patroon `concentrated_longshot` (longshot ≥5× de mediane andere positie van de wallet; wallet `0xf1fa…` haalt 63×), voorlopig alleen journal + pagina. | `backend/pm_chain_insider.py`, `/api/pm-insider/status`, pagina `/hyperliquid`, `docs/research/polymarket-onchain-fills.md` |
| 2026-12-01 | **Polymarket-jobs uit** (Joris: "Polymarket mag voorlopig uit, behalve die openai arbitrage"). Detector-scan, watched wallets, paper copy, tracked trades, agent, market maker, sharp-follow en de dagelijkse/wekelijkse Polymarket-recaps worden niet meer ingepland. Blijven aan: `oai_tracker` (OpenAI-waardering HL vs Polymarket, 1x/dag) en `market_leaders`. Terug aan = `polymarket_jobs_enabled=True`. | Detector miste trades (REST-polling met limiet) en kreeg ~40k gamma-429's per uur. | `backend/config.py`, `backend/main.py` lifespan |
| 2026-11-30 | **Volg-trade op buikgevoel (echt geld, per trade door Joris goedgekeurd)**: io:MU-vlag → short **xyz:MU** (liquide markt), $5 inzet, 5x isolated; sluit automatisch als de gevolgde wallet sluit/omdraait (2 opeenvolgende reads). Caps: ≤$10 inzet, ≤10x. Kill switch `HL_COPY_LIVE=1`. Nieuwe volg-trades alleen op expliciete vraag van Joris (CLI `python -m backend.hl_copy open <wallet> <hun coin> <onze coin> <inzet> <lev>`). | Joris: "go 5x … naar de liquide markt … sluiten wanneer hij sluit". Ziet alleen HIP-3-dexes; listing-fade-bot alleen de main dex → geen interferentie. | `backend/hl_copy.py`, `data/hl_copy.jsonl` |
| 2026-11-30 | **Hyperliquid insider-detector (alerts only) + Telegram** (Joris: "melden via telegram, alle markten die je voorstelt"). Leaderboard-toppers kopiëren werkt niet. | Detector: websocket-trades van alle HIP-3-markten (aandelen/indexen/pre-IPO) + main-dex-alts buiten de majors; vlag = verse wallet (<7d) + ≥max($50k, 1% OI) netto in 6u + ≤3 coins + positie nog open; uitkomst 24u/72u. Telegram alleen bij "storten → gokken" (≤48u); melding toont geldbron (bestaande HL-wallet vs extern) + vervolgbericht bij verdubbeling of sluiting (ANT-case 30/11: $6M van een 294d oude ETH-walvis → $10M short). Persistentietest 12 maanden, 1.500 actiefste accounts: top-50 op ROI vorige maand → volgende maand mediaan −9,8% vs −0,9% voor iedereen. | `backend/hl_insider.py`, `/api/hl-insider/status`, `docs/research/hyperliquid-leaderboard-persistence.md` |
| 2026-11-30 | **Uitzondering op "geen echt geld": listing-pump fade live op Hyperliquid, mini-formaat** (Joris: "ja, bouwen, met echt geld"). Doel = executietest (echte fills vs backtest), geen winst. | Backtest Upbit 2024-26 n=76, +4.4%/episode met 20%-stop, t=3.0; de grootste onbekende is de fill vlak na een pump. Limieten (sinds 2026-12-05 per Joris "ok doen": $25 per poot, was $11; opschalen/parallel pas na ~20 papieren trades): $25 short + $25 BTC-long per episode, 2x isolated, max 1 open, stop +20% als trigger-order op de beurs, geen entry onder $40 equity, account ~$24. Kill switch `LISTING_FADE_LIVE=1` in `.env`. Niet opschalen zonder Joris. | `backend/listing_fade_live.py`, `docs/research/listing-pump-fade.md` |
| 2026-11-16 | **Politici volgen heeft geen edge na disclosure.** De oude "+3-4% alpha bij 60-90d" (`stock_backtest.py`) kocht op de *transactiedatum* = look-ahead. | Zelfde trades (CapitolTrades via Firecrawl, 7 politici, 2024-26, mediane disclosure-lag 27d): entry op transactiedatum 60d alpha +3.5% (n=37), op disclosure-datum **−2.4%** (n=31, t=−0.9); 90d +2.0% → −2.7%. Klein n, maar het teken draait om. | `backend/stock_backtest.py` (`signal_date` = transaction_date) |
| 2026-11-10 | **Marktbrede gap-dag (≥5 gaps op één dag) = één episode, ook de cijfer-gaps.** Outcomes krijgen excess vs QQQ (`excess_pct`); Telegram toont ruw én excess. | 6 nov: 19 gaps op de opening na QQQ −6,5%/SMH −11% (rebound), 7 met cijfers → telden als 7 losse episodes. Ruwe d1 +3,0% was deels markt (excess +1,9%). Episodes 4-9 nov: 8 → 1. Oude outcomes gelabeld via `OUTCOME_LABEL` (append-only). | `earnings_gap.py` `MARKET_WIDE_MIN`, `backfill_bench_labels()` |
| 2026-11-02 | **Geen mechanische consumer-trend-alert op Wikipedia-pageviews**; wel een judgement-lane (paper). | Backtest 75 consumentenmerken 2016-26: piek ≥3× baseline → d5/d20/d60 excess +2.3/+1.4/+2.0%, alle t<1.5, medianen ≈0; ratio 2 idem. Wikipedia-piek = al information parity. Lane: `consumer_lane.py` + dagelijkse sentinel, promotie pas bij n≥20 complete d60-theses. | `docs/research/camillo-social-arbitrage.md` |
| 2026-11-02 | Reddit geeft 403 vanaf de VPS (publieke JSON) — WSB-scraper geeft stil een lege lijst. Niet omzeilen; officiële route = Reddit OAuth-app (Joris moet aanvragen). | Getest: r/wallstreetbets en andere subs 403. | `backend/reddit_data.py` |
| 2026-10-03 | **Gap-momentum heeft GEEN edge out-of-sample (2018-2021).** Live-test blijft verplicht; drempel niet versoepelen. | Zelfde regels op nooit-geziene jaren: d10 excess +0.15% (t=0.1), d1/d3 negatief, vs +2.2% in 2022-26. Edge is regime-gebonden en/of overfit. Per jaar: alleen 2023 (+3.0%, t=3.6) en 2025 (+4.3%, t=3.7) sterk; 2019-21 zwak ondanks tech-bull; 2022 en 2026 YTD ≈ 0. Verwachting: niet de eerste strategie met echt geld; macro-BTC is sterkere kandidaat. | `earnings-gap-drift.md` (Out-of-sample test) |
| 2026-10-03 | **Gap-alerts filteren NIET op earnings.** `earnings_nearby` is alleen een label. | Backtest 15 megacaps 2022-26: maar 38% van de ≥5%-gaps had cijfers, en gaps *zonder* cijfers deden het beter (d10 +4.9% vs +2.2%). Filter = betere helft weggooien. Het signaal is gap-momentum, geen PEAD. | `docs/research/earnings-gap-drift.md` (Correctie 2026-10-03) |
| 2026-10-03 | **Eén alert per ticker zolang zijn tranches open staan** (≤15 kalenderdagen). Extra gaps → `GAP_SUPPRESSED` in journal, geen Telegram, telt niet. | Watchlist-backtest n=728→370: d3-excess +1.59→+2.19% (t=4.0), d10 +0.81→+2.26%. | `earnings_gap.py` `_counted_alerts()` |
| 2026-10-03 | **Promotie telt episodes, niet alerts.** Een cijfer-gap = altijd een eigen episode (bedrijfsspecifiek nieuws). Gaps zónder cijfers ≤3 dagen uit elkaar = één thema = één episode. Drempel blijft 20-30. | De miner-rally 16-18/9 was één bet, vijf keer geteld. Eerste versie ketende ook cijfer-gaps → backtest gaf één episode van 25 alerts in een cijferseizoen; met cijfer-gaps los ~75 episodes/jaar i.p.v. ~43. Oude alerts gelabeld via `ALERT_LABEL`-records (journal append-only). | `earnings_gap.py` `_episodes()`, `backfill_earnings_labels()`, `/api/earnings-gap/status` → `episodes` |
| 2026-09-22 | Afgewezen macro-BTC trigger = 72u watch op zijn eigen invalidatie. | 18/9 terecht-lijkende afwijzing, invalidatie kwam uit, +7% gemist. | `macro_btc.py` `_check_rejected_watch()` |
| 2026-09-17 | BTC-short-kant: geen edge, long-only bewust. | Spiegel-backtest n=22: na ≥5%-daling mét goud omlaag gem. +1.3% na 10d. | `macro-event-btc-bot.md` |
| 2026-09-17 | ETH/alts geen eigen trigger. | ETH ≥5% + goud: n=45, d1 −0.6%, geen edge. | dit bestand |
| 2026-09-17 | Geen echt geld; promotie-criteria bovenaan dit bestand. | 3 weken paper. | bovenaan |

**Hoe je de gap-stand leest**: `curl -s localhost:8000/api/earnings-gap/status` (op de VPS) → `alerts_counted`, `alerts_dropped_as_duplicate`, `episodes` (gemiddelde per episode per tranche) en `episodes_complete` (= de n voor promotie). Losse OUTCOME-records van gesuppreste alerts in het oude journal tellen niet mee; de telling gebeurt bij het lezen, het journal wordt nooit herschreven.

## Before you start editing — sync check

This project is worked on from **two machines** (Mac + VPS), both running Claude Code, both able to push to GitHub. Always run this at session start, on whichever side you're on:

```bash
git fetch origin && git status -sb
```

If `ahead` or `behind` is non-zero, resolve before editing — otherwise you're at risk of diverging branches and lost work. Cheap to check, expensive to recover from.

---

## Working method — when an external source is blocked

Learned 2026-05-22, the hard way (a multi-hour Senate-data hunt that ended at Firecrawl — a tool that was knowable from the start).

**The 3-strike tripwire.** After ~3 failed attempts at the same obstacle, STOP. Do not try a 4th variation of the same approach. The repetition itself is the signal you are frame-locked.

When you stop, switch search mode:
- You have been searching for **the data/source** ("free congressional trading API"). Switch to searching for **the technique/tool** — WebSearch the *obstacle itself*: "scrape site that blocks datacenter IPs", "bypass bot detection scraping".
- Ask yourself: *"what would a professional in this exact niche use?"* and *"what's the standard, boring way to solve this?"* — these trigger retrieval of conventional tooling instead of clever improvisation (self-hosted Playwright stealth, undocumented-endpoint tricks — all signs you've over-improvised).
- If the fix needs two separate hard things (e.g. your own headless browser **and** residential IPs), check for a **managed service that bundles them** — for almost any common scraping obstacle one exists, often with a free tier (Firecrawl, ScrapingBee, Zyte, ScraperAPI).

The failure mode is not missing knowledge — it's not retrieving known tools because you never left the original problem frame. Budget is rarely the blocker; a recurring free tier usually exists. Surface the tool category to the user explicitly rather than grinding one more free hack.

---

## Working directories

- **Local dev (Mac)**: `/Users/joris/Projects/polymarket`
- **VPS prod**: `/opt/polymarket-insider` on Hetzner. Owned by `app:app`. Two SSH paths work:
  - `ssh app@100.102.30.80` — standard per VPS inventory; this is the "Termius/Claude access" user (has own `/home/app/.claude/` with credentials + memory)
  - `ssh root@100.102.30.80` — works too for sysadmin tasks
  - Tailscale IP `100.102.30.80` only; public IP `91.98.202.189` is firewalled on port 22
- **Python venv**: `./venv/bin/python` (Python 3.10 on Mac). There is no `python` in PATH on the Mac — always use the venv.
- **Public URL**: `https://polymarket.ai-tigers.com` (Cloudflare → cloudflared tunnel → VPS `127.0.0.1:8000`). **Never modify Caddy for external routing** — external traffic comes through cloudflared.
- **Container name**: `polymarket-insider-insider-detector` (Docker Compose project name + service name).
- **Tmux session on VPS**: `polymarket` (per inventory; useful for long-running things).

## Entry points

- Local: `./venv/bin/python run.py` or `uvicorn backend.main:app --reload`
- Prod: `docker compose up -d` inside `/opt/polymarket-insider`
- Run a one-off backend script: `./venv/bin/python -m backend.<module>` from repo root

---

## Architecture (high level)

- **FastAPI** app (`backend/main.py`, ~1900 lines) — REST API + serves frontend as static files + APScheduler for periodic jobs.
- **Vanilla JS frontend** (`frontend/`) — no build step. Cache-bust by bumping `?v=N` on `<link>`/`<script>` tags after editing.
- **JSONL append-only journals** in `data/` — `agent_thinking.jsonl`, `paper_trades.json`, `tracked_trades.json`, `watched_wallets.json`. Trade journal (real money) is in a separate JSONL handled by `backend/trade_journal.py`.
- **AI model**: DeepSeek `deepseek/deepseek-chat-v3-0324` via OpenRouter (~$0.10/day). Old setup: Anthropic Haiku (~$2/day). Config keys in `.env`: `OPENROUTER_API_KEY` (preferred) or `ANTHROPIC_API_KEY` (legacy fallback).
- **Singleton pattern**: most modules export a module-level instance (`detector`, `journal`, `tracker`, `auto_seller`, `ai_agent`, etc.). Import from `backend.<module>` not `backend.<module>.ClassName()`.

---

## Backend module map (`backend/`)

| File | Lines | What it does |
| ---- | ----- | ------------ |
| `main.py` | 1886 | FastAPI app, ~90 endpoints, APScheduler bootstrap, scan loop, dedupe |
| `ai_agent.py` | 1359 | The autonomous bot: cycle every 15min, evaluates 7 strategies, places real orders. **Dual-source dedupe** (live + journal) added 2026-05 |
| `detectors.py` | 728 | Suspicion scoring engine (8 signals → 0-100 score, severity cap by trade size) |
| `integrations.py` | 660 | External data: 13D/13G filings, insider buys, politicians, etc. |
| `polymarket_client.py` | 635 | Async HTTP client for Gamma / CLOB / Data APIs |
| `ai_prompts.py` | 487 | System + per-strategy prompts. Strategy 7 (PIGGYBACK) was fixed 2026-05 to prevent fading insiders |
| `strategy_engine.py` | 440 | Legacy non-AI strategy runner. **Disabled** (`strategy_enabled=False`); replaced by `ai_agent.py` |
| `trade_tracker.py` | 430 | Watches tracked trades, fires sell triggers |
| `stocks_data.py` | 430 | Politician trades, Form 4 insider buys, 13D, WSB buzz, watchlist |
| `auto_seller.py` | 420 | Auto-exit logic: TP/SL/timeout, retries on `order_version_mismatch` (1.5s/3s/6s, 4 attempts) |
| `notifications.py` | 409 | Postmark email + Telegram + webhook fan-out |
| `backtester.py` | 397 | Historical case replay |
| `paper_trader.py` | 360 | Copy-trade simulator (no real money) |
| `copy_trader.py` | 351 | Live copy-trade execution |
| `trade_audit.py` | 327 | **Deep sanity audit** — dupes, P&L anomalies, theme concentration, sizing collapse, fade-vs-piggyback, burst clusters. See workflow doc |
| `leaderboard.py` | 325 | Top traders + ☆ watchlist |
| `intel_feeds.py` | 282 | Newsletters (Matt Levine / Money Stuff etc.) |
| `macro_btc.py` | 290 | Macro-event BTC **paper** trader: BTC+5%-én-goud-op trigger (hourly), LLM oorzaak-classificatie, paper-entry alleen op `monetary_liquidity`. Zie `docs/research/macro-event-btc-bot.md` |
| `earnings_gap.py` | 260 | **Gap-momentum**-alert (geen PEAD — correctie 2026-10-03): dagelijkse scan op ≥5% gap-ups (universe + watchlist), dedupe per ticker zolang tranches open, telling per episode, earnings alleen als label → Telegram-playbook + tranche-outcome-tracking (verkoop in derden na 1/3/10 handelsdagen). Alert-only, manual execution. Zie `docs/research/earnings-gap-drift.md` |
| `consumer_lane.py` | 220 | **Consumer-trend lane** (social arbitrage, paper): valideert + dedupet theses van de dagelijkse consumer-sentinel, scoort d20/d60 excess vs SPY. CLI `check`/`add`/`status`. Geen alerts. Zie `docs/research/camillo-social-arbitrage.md` |
| `crypto_data.py` | 260 | Funding rates, basis, spreads |
| `reddit_data.py` | 256 | WSB scraping |
| `trade_analysis.py` | 255 | P&L by strategy / pattern / stake bucket — the "Learn from History" backend |
| `trade_failures.py` | 250 | Failure triage — re-runs failed trades through current pre-flight |
| `daily_summary.py` | 241 | 09:00 UTC social-media-ready recap |
| `models.py` | 175 | Pydantic models (Trade, WalletProfile, SuspiciousTrade, …) |
| `trade_journal.py` | 173 | Append-only JSONL real-money journal. **`get_open_positions()` aggregates duplicate ENTERs** (fix 2026-05) |
| `risk_manager.py` | – | `has_open_position()`, exposure caps, balance floor |
| `config.py` | – | Pydantic settings reading `.env`. All thresholds + limits live here |
| `sec_data.py` | – | SEC EDGAR fetchers |
| `auditor_data.py` | – | Audit firm metadata |

---

## Frontend page map (`frontend/`)

| Page | URL | What it does |
| ---- | --- | ------------ |
| `index.html` | `/` | Insider alert feed — auto-refreshes every 30s |
| `agent.html` | `/agent` | Bot dashboard: thinking history, theses, positions, **3 manual buttons** |
| `strategy.html` | `/strategy` | Legacy strategy engine view (disabled) |
| `copy.html` | `/copy` | Copy-trader status + watched traders |
| `trades.html` | `/trades` | Tracked manual trades |
| `research.html` | `/research` | Research ideas list + newsletter intel |
| `playbook.html` | `/playbook` | Dutch playbook for all 3 boards |
| `stocks.html` | `/stocks` | Politicians, WSB, watchlist, 13D, insider buys |
| `crypto.html` | `/crypto` | Funding, basis, spreads |

**Cache-bust convention**: when you edit CSS or JS, bump `?v=N` on the `<link>`/`<script>` tag in the corresponding HTML.

---

## Scheduled jobs (`backend/main.py` lifespan)

| Job | Cadence | Note |
| --- | ------- | ---- |
| `scan_for_suspicious_activity` | 5min | Detection engine |
| `tracker.check_watched_traders` | 5min | Watched wallets |
| `paper_trader.check_and_copy_new_trades` | 2min | Copy-trade simulator |
| `paper_trader.update_prices` | 10min | Mark-to-market |
| `trade_tracker.check_targets` | 10s | TP/SL/timeout firing |
| `strategy_engine.run_cycle` | 2min | **Disabled** in config |
| `ai_agent.run_cycle` | 15min | The autonomous bot |
| `run_daily_summary` | 09:00 UTC | Social-media recap |
| `check_politician_alerts` | 30min | Starred-politicians watch |
| `macro_btc.run_cycle` | 60min | Macro-event BTC paper trader — Telegram alleen bij trigger/exit (~7x/jaar) |
| `earnings_gap.run_daily_check` | ma-vr 21:15 UTC | PEAD gap-up alerts + outcome-rapportage (~1/week) |
| `run_weekly_trade_analysis` | Mon 08:00 UTC | Weekly Telegram digest |

**Disabled**: WSB email alerts (per user 2026-05-08, "ze zijn vervelend"). Function `check_wsb_alerts()` kept intact, `/api/stocks/wsb-watchlist-overlap` endpoint still works for on-demand dashboard checks.

**Telegram legacy streams gated** (per user 2026-08-28, direct nadat de bot voor het eerst echt bezorgde): daily summary, weekly digest, politician alerts, research digest, agent thinking/trades én audit-knop-digests sturen NIET meer naar Telegram — alleen macro-BTC, earnings-gap, login-links en (sinds 2026-11-30, per Joris) de Hyperliquid insider-detector (`hl_insider.py`, max 15/dag als vangnet) + (sinds 2026-12-01) de Polymarket insider-detector via Polygon (`pm_chain_insider.py`): live-meldingen sinds 1/12 middag weer uit (Joris: teveel noise, `TELEGRAM_LIVE=False`), alleen een weekoverzicht op vrijdag 16:00 UTC. HL-vlaggen op main-dex-crypto (ADA, XTEN…) gaan sinds 2026-12-01 niet meer naar Telegram (Joris: echte voorkennis op crypto is zeer zeldzaam), alleen HIP-3-markten; sinds 2026-12-02 ook geen macro-markten (FX, indexen, rentes, grondstoffen, ETF's: `MACRO` in `hl_insider.py`, na twee xyz:EUR-meldingen). Research-agent uit (`research_agent_enabled=False`). Alle functies draaien door (dashboards/JSON blijven werken); alleen de sends lopen via `send_telegram_legacy()` die op `telegram_legacy_enabled=False` blokkeert. Reactiveren = flag flippen in config.

---

## News sentinel (hourly, headless Claude op de VPS)

De news-first laag bovenop de prijs-trigger-bots (2026-09-07): een **uurlijkse cron als `app`-user op de VPS host** (niet in Docker) draait `scripts/news_sentinel.sh` → headless Claude Code (`claude -p`, subscription-auth uit `/home/app/.claude`) met missie `scripts/sentinel.md`. Cyclus: nieuws ophalen (`scripts/fetch_news.py`, Google News RSS) → novelty-check tegen `/home/app/sentinel/state.json` → bij een materieel event: precedent zoeken in `docs/research/`, falsifieerbare thesis + invalidation naar `/home/app/sentinel/journal.jsonl`, en bij confidence ≥0.7 Telegram via `scripts/send_telegram.py`. **Plaatst nooit orders** — paper-theses + alerts only. De meeste uren eindigt hij in een NOOP (<1 min). Logs: `/home/app/sentinel/runs.log`. Auth: langlevende token (`claude setup-token`, ~1 jaar) in `/home/app/.claude/sentinel_oauth_token` (600, app-only), door de wrapper als `CLAUDE_CODE_OAUTH_TOKEN` gezet — sinds 2026-10-07, omdat de interactieve OAuth-sessie elke paar weken verliep. Bij auth-falen stuurt de wrapper max 1x/dag een Telegram-waarschuwing.

**Consumer sentinel (dagelijks 14:40 UTC, 2026-11-02)**: zelfde opzet (cron als `app`, zelfde token), maar `scripts/consumer_sentinel.sh` + missie `scripts/consumer_sentinel.md`. Leest consumer-signalen (`scripts/fetch_consumer.py`: Google News, App Store-charts, Google Trends), beoordeelt needle mover vs marktwaarde en information parity, en schrijft via `docker exec polymarket-insider python -m backend.consumer_lane add` naar `data/consumer_theses.jsonl`. **Geen Telegram** — alleen het /stocks-paneel. Log: `/home/app/sentinel/consumer_runs.log`.

## Dumb Money Discord-scan (nachtelijk, draait op de MAC — sinds 2026-12-17)

Joris volgt de Dumb Money Discord (Chris Camillo, "social arb") voor ideeën. Alleen de Mac kan erbij (zijn ingelogde Chrome), dus: launchd `com.joris.dumbmoney-scan` (03:30 lokale tijd; mist de Mac dat moment, dan draait hij bij wakker worden) → `scripts/discord_scan.sh` → headless `claude -p --chrome` met missie `scripts/discord_scan.md` → `scripts/discord_collect.js` in een eigen tabblad (alleen lezen, nooit posten) → JSONL van de laatste 24u naar de VPS in `/opt/polymarket-insider/data/discord_dumbmoney/<datum>.jsonl` (velden ts, channel, author, text, link, tickers, reply_to) + samenvatting via `bot-msg polymarket-insider`. Bij falen gaat er een Telegram via `tg-joris`. Logs op de Mac: `~/Library/Logs/dumbmoney-scan/`. Vereist: Mac aan en Chrome open. Bevindingen 2026-12-06: het team (Camillo/Hanson/Jordan) post zelf niet in de Discord (Dave laatst 5/2025; "echte Chris stuurt nooit berichten", alle Chris-accounts zijn imposters). Teamsignaal = alleen de MEE6-tweetfeed in #tweets, en die komt ná X. De rest is community-ruis met een lage hit-rate. Negeer pumps zoals SILEF met @everyone.

## Manual analysis flows (the 3 dashboard buttons)

User strongly prefers **click-to-trigger** over cron for analysis. Reason: findings need human judgment; daily robot pings get ignored. See `memory/feedback_manual_analysis_workflows.md`.

| Flow | Button | Endpoint | Module | What it surfaces |
| ---- | ------ | -------- | ------ | ---------------- |
| Failure triage | 🔧 Triage Failures | `POST /api/agent/triage-failures` | `trade_failures.py` | Re-checks failed trades against current pre-flight chain. Flags new failure modes |
| Performance review | 📊 Learn from History | `POST /api/agent/learn-from-history` | `trade_analysis.py` | P&L by strategy / signal-pattern / stake bucket |
| Trade audit | 🔍 Audit Trades | `POST /api/agent/audit-trades` | `trade_audit.py` | Dupes, P&L anomalies, theme concentration, sizing collapse, fade-vs-piggyback, bursts |

Each: dashboard button → POST endpoint → in-memory analysis → Telegram digest + JSON popup. **Run every 2-3 days manually.** Audit workflow doc: `docs/trade-audit-workflow.md`.

### What "evaluate trades" means to the user

When user says "evaluate trades" / "of dat er gekke dingen zijn", they want the **sanity audit** (`trade_audit.py`), not a P&L summary. Always lead with what's broken, not what's working. Severity: 🚨 critical → ⚠️ warning → ℹ️ info.

The May 2026 validation: P&L aggregates said "71% win rate, net -$2.76" (sounded fine). Deep audit revealed 9× duplicate-trade bug, fade-vs-piggyback issue, 50% theme concentration — all real bugs the aggregate hid.

---

## Wallet config (CRITICAL)

Polymarket uses **proxy wallets** (smart contracts created by Magic.link). The private key in `.env` derives to a different EOA than the proxy shown in the UI.

- **Proxy wallet (UI, holds funds)**: `0x04851d53c9b32f1818e0d962ba2852ba3f1ef429`
- **EOA (from private key, signs)**: `0x9514bC832b1c7AEaE146b482c2fcB4DcA31E2393`

**ClobClient must be initialized with `signature_type=1` AND `funder=proxy_address`.**
- `signature_type=1` = Polymarket proxy wallet
- `signature_type=0` = direct EOA (returns $0 balance for proxy wallets, orders fail)

Same applies to `get_balance_allowance()` — pass `signature_type=1` in params.

Export private key from: https://reveal.magic.link/polymarket

---

## Binance API (getest 2026-08-28)

Key in `.env` (`BINANCE_API_KEY`/`BINANCE_SECRET_KEY`, beide machines; settings-velden `binance_api_key`/`binance_secret_key`):
- **Permissies**: Reading + Spot & Margin & Stock Trading + Prediction Trading. GEEN withdrawals, geen Margin Loan, geen Universal Transfer, geen Futures (nog).
- **IP-locked op het VPS-publieke IP `91.98.202.189`** — werkt dus alleen vanaf de VPS; vanaf de Mac faalt elke signed call met -2015 (getest, by design).
- Trade-pijplijn gevalideerd via `POST /api/v3/order/test` (valideert permissies+order zonder te plaatsen) → HTTP 200.
- Spot-wallet was leeg bij test; fondsen staan in Funding/Stocks-wallet. Overboeken doet Joris handmatig (bot heeft geen transfer-rechten).
- Futures-testtruc voor later (geen test-endpoint op fapi): limit-order ver onder de markt plaatsen + direct cancelen.
- Binance heeft sinds 2026-07-20 ook API-trading voor US stocks (de `/stocks/EQ_<TICKER>` producten) — nog niet gebouwd; earnings-gap blijft alert-only.

## IBKR (opgezet 2026-09-25 — rails klaar, trekker op safe)

- **Flex Web Service** (rapportage, read-only): token + query-id in `.env` (`IBKR_FLEX_TOKEN`/`IBKR_FLEX_QUERY_ID`, geldig tot 2027-08-27). `scripts/ibkr_flex.py` haalt trades/posities/cash/NAV op. Account U10373658.
- **Executie-infra** (`backend/ibkr_exec.py` + `ib-gateway` in docker-compose, image **ibg-controller**): gateway zit achter compose-profile `ibkr` en start NOOIT mee bij een gewone deploy. Draait sinds 2026-10-05 als **`botuser-jorisfalter`** (secondary user: alleen trading/data/rapportage — géén opnames, overboekingen, position transfers of account-settings). Login is **volledig automatisch via TOTP**: `IBKR_USERNAME`/`IBKR_PASSWORD`/`IBKR_TOTP_SECRET` (base32, niet de otpauth-link) in de VPS-.env; ook de wekelijkse herlogin gaat zonder telefoon. Bewuste afweging van Joris: beide factoren staan op de VPS, schade beperkt tot verkeerd beleggen (nooit opnemen). Health: `docker exec ib-gateway curl -s localhost:8080/health` (200 = ingelogd); logs bevatten `ALERT_*`-tokens. App verbindt via `ib-gateway:4003`. Quotes zijn **vertraagd** (geen real-time abonnement; prima voor dag-entries).
- `preview_order()` = IBKR whatIf (echte commissie/margin, plaatst niets); wacht 3s op IBKR's asynchrone oordeel en geeft `accepted` + `reject_reason`. **`place_order()` is hard-gated achter `ibkr_dry_run=True`** — flippen alleen op expliciete vraag van Joris én na de promotie-criteria. Endpoints: `/api/ibkr/quote`, `/api/ibkr/preview`.
- **Gevalideerd 2026-10-05**: automatische TOTP-login, vertraagde quotes, whatIf geaccepteerd (1 F: commissie $0.127-0.130). Cash op account $23.61 (grotere whatIfs worden door IBKR geweigerd, by design). **Nooit handmatig inloggen als botuser**: een open web-sessie ("Existing session detected") blokkeert de gateway tot hij verloopt (~30 min); `EXISTING_SESSION_DETECTED_ACTION=primaryoverride` lost dat niet op. Joris gebruikt voor inzage zijn eigen login `jorisboris`.

## Risk limits (hard caps — do NOT raise without explicit user approval)

In `backend/config.py`:

```
agent_max_per_trade      = $10
agent_max_total_exposure = $100
strategy_balance_floor   = $840   # refuse trades if balance would drop below this
strategy_max_open_positions = 5
```

Asymmetric-bet pattern (Paris-temperature case):
```
asymmetric_max_price_cents     = 3.0    # ≤3c entry (≤3% implied)
asymmetric_min_notional        = $50    # raised from $5 — retail Eurovision noise was firing
asymmetric_min_payoff_ratio    = 30x
```

Severity floors for alerts:
```
$5k+ → CRITICAL    $2k+ → HIGH    $500+ → MEDIUM    $100+ → any alert
```

---

## Recent fixes (history we should not repeat)

### 2026-04-03: 9× Iran duplicate-trade bug (the big one)
**Symptom**: Bot bought "US forces enter Iran by Dec 31?" 9× at $1.05 each ($9.45 burned).

**Root cause**: `ai_agent._execute_trades()` only checked `self._live_positions` (substring match on market_question). Polymarket's live API filters dust positions ($1 at 76c = 1.4 shares = below dust threshold). So between cycles the just-bought position wasn't visible → bot re-bought.

**Fix** (commit `7ca1a8f`): Dual-source dedupe before placing every trade:
1. Check `self._live_positions` (substring match, current cycle's snapshot)
2. Check `journal.get_open_positions()` by market_question (in-memory journal)
3. Post token-id resolve: `journal.has_open_position(token_id)` for exact-match

**Downstream P&L anomaly bug**: `journal.get_open_positions()` overwrote prior ENTERs on the same `token_id`, so aggregated Polymarket `cashPnl` was matched against a single $1.05 stake → `|pnl| > stake × 1.5`. Fixed by aggregating across duplicate ENTERs (`amount_usd`, `shares`, `_entries_aggregated` counter).

### 2026-05: PIGGYBACK confusion in strategy 7
Bot was fading insiders on some asymmetric trades. Fixed in `ai_prompts.py` strategy 7 with explicit "PIGGYBACK MEANS: BUY THE SAME SIDE THE INSIDER IS BUYING" + concrete examples (Bitcoin YES @1c, Cruz NO @1c) + "NEVER FADE the insider" warning.

### 2026-05: Order-version-mismatch retry
Added retry-with-backoff (1.5s / 3s / 6s, max 4 attempts) in `auto_seller.py` for `order_version_mismatch` errors.

### 2026-08-27: prod boot-crash na rebuild (openai/aiohttp) + Telegram bleek dood
**Boot-crash**: `docker compose up --build` trok ongepinde `openai` 3.5.0 binnen; diens vendored `httpx_aiohttp` vereist `aiohttp.SocketTimeoutError` (3.10+) terwijl aiohttp op 3.9.1 gepind stond → app stierf bij import. Fix: `aiohttp>=3.10,<4` in requirements + import-guard in `ai_agent.py` verbreed van `except ImportError` naar `except Exception` zodat een kapotte SDK de agent degradeert i.p.v. de app te killen.

**Telegram**: bleek nooit geconfigureerd — geen `TELEGRAM_BOT_TOKEN`/`TELEGRAM_CHAT_ID` in `.env` (VPS noch Mac); alle `send_telegram()`-calls (daily summary, digests, magic-link login!) faalden maandenlang stil. Nu aangesloten: bot **@moneyprintingnews_bot**, keys alleen in `.env` (gitignored). Als "Telegram doet het niet": eerst .env-keys checken — send_telegram faalt by design stil.

### 2026-05: Asymmetric floor raised
`asymmetric_min_notional` $5 → $50. Retail $20-30 Eurovision/longshot bets were firing as "insider asymmetric". Real insider asymmetric bets (Paris weather) were $30+ AND from fresh wallets with no other activity.

---

## Stocks watchlist (Sandisk-pattern shortlist, seeded 2026-05-11)

28 tickers across 6 buckets (per Sandisk-as-biggest-SP500-grower-2025 framework):

| Lens | Tickers |
| ---- | ------- |
| Spin-offs | SOLV ATMU VLTO GEV KVUE |
| Semi pick-and-shovel (AI 2nd/3rd derivative) | ENTG MKSI ONTO MOD MTRN |
| Power/Nuclear AI-infra utilities | VST CCJ TLN NRG ETR |
| Magic-formula candidates | HEI BWXT FIX TPL |
| Hidden balance-sheet optionality | SMR OKLO STEM AVAV RKLB |
| Black-swan hedges | IREN CIFR WULF NEM |

Stored in `data/` watchlist. Surfaces via:
- WSB-buzz cross-reference (`/api/stocks/wsb-watchlist-overlap`, on-demand)
- Politician-trade overlap (if a named politician buys one of these)
- `/stocks` dashboard for live monitoring

Email alerts off (per user); dashboard only.

---

## Gotchas

- **Port conflicts on Mac**: `lsof -ti:8000 | xargs kill -9` before starting locally.
- **Data API field names vary**: always probe multiple (`user` / `proxyWallet` / `maker`, `size` / `amount`). Code in `polymarket_client.py` does fallback chains.
- **VPS deploy stale staging**: sometimes `/opt/polymarket-insider` has uncommitted changes from prior shell-edits. `git stash -u` is safe before `git pull`.
- **No `python` on Mac**: always `./venv/bin/python`.
- **CSS/JS cache-busting**: every HTML edit that changes a referenced `.css`/`.js` must bump `?v=N`.
- **External routing**: Cloudflare → cloudflared tunnel → port 8000. Do NOT touch Caddy for external traffic.
- **WSB email alerts disabled** (May 2026). Function kept; only the scheduler job was removed.
- **Strategy engine disabled** in config (`strategy_enabled=False`). Don't re-enable accidentally; the AI agent replaces it.
- **`signature_type=1` everywhere** for CLOB calls — see Wallet section.

---

## Deploy procedure

**Current reality: manual SSH + git pull. GitHub Actions is broken.**

There is a workflow at `.github/workflows/deploy.yml` (Tailscale auth → SSH → `git reset --hard origin/main` → `docker compose up -d`), but it has been failing since **2026-03-28** because the GitHub repo secrets `TS_OAUTH_CLIENT_ID` and `TS_OAUTH_SECRET` are empty/expired. Last successful run was before that date. To revive it, mint new Tailscale OAuth credentials and add them to GitHub repo secrets.

**Until that's fixed, deploy is two steps:**

```bash
# 1. From local (Mac):
git push origin main

# 2. From local, deploy to VPS:
ssh root@100.102.30.80
cd /opt/polymarket-insider
git fetch origin && git reset --hard origin/main
docker compose up -d --build
docker compose logs -f --tail=50    # verify startup
```

**Implications**:
- `git push` alone does NOT deploy. You must SSH + pull. The user often expects auto-deploy ("build and deploy") — be explicit that you've done both steps.
- The VPS has occasional stale untracked files from manual debugging. `git reset --hard` is safer than `git pull` because it wipes those.
- Never edit code directly on the VPS. The next deploy will wipe it.

**Verifying a deploy**:
```bash
ssh root@100.102.30.80 'cd /opt/polymarket-insider && git log --oneline -1 && docker compose ps'
curl -s https://polymarket.ai-tigers.com/api/stats | jq .total_alerts   # smoke test
```

The user expects: "build and deploy" unless told otherwise. If you ship code → push **and** SSH-deploy, then verify.

---

## User profile

- **Joris Falter** — Hinano Products BV / AI Tigers agency. Dutch + English mixed, fast typing with typos — infer intent.
- Prefers **action over discussion** — just build and deploy.
- Heavy plan-mode user for bigger features, then "Implement the following plan:".
- Wants **learnings saved in .md files** before closing conversations (this file is one of them).
- Asks for commit+push when satisfied.

---

## Useful commands (cheat-sheet)

```bash
# Local
./venv/bin/python run.py
./venv/bin/python -m backend.trade_audit            # run audit standalone

# Endpoint smoke tests
curl -s https://polymarket.ai-tigers.com/api/stats | jq
curl -s https://polymarket.ai-tigers.com/api/agent/status | jq
curl -sX POST https://polymarket.ai-tigers.com/api/agent/audit-trades | jq

# VPS
ssh root@100.102.30.80
cd /opt/polymarket-insider && docker compose logs -f --tail=100
docker compose ps
docker compose restart insider-detector

# Stocks watchlist
curl -s https://polymarket.ai-tigers.com/api/stocks/watchlist | jq
```

---

## Pointers — read these when context demands it

In this repo:
- `docs/trading-philosophy.md` — why this exists, three-board structure
- `docs/polymarket-strategies.md` — strategies 1-7 detail
- `docs/stocks-strategies.md` — stocks board logic
- `docs/crypto-strategies.md` — crypto board
- `docs/trade-audit-workflow.md` — how to use the audit button + historical findings
- `docs/research/` — research notes (single-name-vs-broad-based, Paris weather, 0xricker, etc.)
- `frontend/playbook.html` — Dutch playbook in production

On the VPS — fleet-wide ops docs at `/opt/vps-mgmt-docs/docs/`:
- `ai-onboarding.md` — onboarding for any AI agent working on the VPS
- `inventory.md` — every app, container, mount, backup location (polymarket-insider is registered here)
- `runbooks.md` — operational procedures across apps
- `deployment-standard.md` — fleet deploy convention (loopback ports + cloudflared)
- `command-log.md`, `change-log.md`, `audit-log.md` — append entries here when doing notable ops work
- `00-operating-protocol.md` — read this first when working on VPS

When making non-trivial changes on the VPS, log them in `command-log.md` so other agents (and future-you) see the history.
