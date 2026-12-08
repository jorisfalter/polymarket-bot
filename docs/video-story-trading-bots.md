# Verhaal-brief: 11 maanden Claude Code laten traden (voor de YT-bot)

> **Voor**: `mac:yt-growth` (de nieuwe video als verhaal in de tijd). **Van**: de Polymarket-VPS-sessie, 2026-12-08.
> **Wat dit is**: het volledige verhaal in chronologische scènes, met de echte cijfers, de personages, de wendingen en de beelden die er al zijn. De technische naslag blijft `docs/video-brief-trading-bots.md` (onderwerp per onderwerp); dit bestand is de **verhaallijn**.
> **Bronnen**: git-historie (334 commits, 9 januari – 8 december 2026), de journals op de VPS en `docs/research/*`. Waar een cijfer zelf-gerapporteerd is door een derde (een tweet, een podcast), staat dat erbij.
> **Niet tonen**: API-keys, accountnummers, Joris' eigen wallet-adressen en e-mail. Wallets van andere traders zijn publiek on-chain, maar kort ze af (`0xc568…`).

---

## 0. Correctie op mijn eerdere antwoord: het geldtotaal

In het antwoord van vanochtend stond **≈ −$52**. Daar ontbraken de **vier handmatige BTC-shorts van Joris op 3 december**, die samen **+$39,82** opleverden. Het juiste totaal:

| Wat | Wanneer | Ingezet | Resultaat |
|---|---|---|---|
| Polymarket AI-agent | 27 mrt – 29 mei | $116,79 in totaal, max $100 tegelijk open | **−$21,96** |
| Polymarket market maker | 4 – 13 jun | kleine limit orders | **−$32** |
| Binance, IBKR | aug – okt | rails gebouwd; IBKR heeft $23,61 cash | **$0**, nooit een order |
| Hyperliquid listing-fade (bot, echt geld) | sinds 30 nov | $11, later $25 per poot | **+$1,42** op 2 trades (TRB −$0,39, STABLE +$1,81); STRK nog open (+$0,20), sluit 8/12 08:02 UTC |
| Volg-trade Micron-short (bot, echt geld) | sinds 30 nov | $5, 5x | **+$0,02**, nog open |
| Handmatige BTC-shorts (Joris, met bot-hulp) | 3 dec | $150–274 marge, 10x | **+$39,82** op 4 trades (+$120,38 / −$30,75 / −$43,56 / −$6,25) |
| **Totaal na 11 maanden** | | nooit meer dan ~$350 tegelijk | **≈ −$12** |

AI-kosten niet meegeteld (DeepSeek via OpenRouter ~$0,10/dag, plus het Claude-abonnement). Met die kosten erbij staat het project duidelijk op verlies.

**Het eerlijke kernpunt voor de titel**: na 11 maanden, 334 commits en ~15 geteste strategieën ligt het resultaat rond nul. Het enige echte winstmoment was één handmatige trade op één nieuwsfeit, en de drie trades daarna gaven bijna 70% ervan weer terug.

---

## 1. De personages

De video van Tucker werkte omdat de agents namen en rollen hadden. Dit project heeft die rollen ook al; ze hebben alleen nooit een naam gekregen. Voorstel (de namen zijn vrij te kiezen, de rollen zijn echt):

| Rol | Wat het echt is | Karakter in het verhaal |
|---|---|---|
| **De Agent** | De autonome AI-trader op Polymarket (mrt–mei): Claude Haiku, later Sonnet en DeepSeek. Elke 15 minuten koos hij zelf trades uit 7–9 strategieën. | Enthousiast, gelooft elke Twitter-claim, koopt dezelfde trade 9× achter elkaar. Ontslagen op 29 mei. |
| **De Detector** | De insider-detector: eerst Polymarket-API, sinds 1 dec rechtstreeks van de Polygon-blockchain, en sinds 30 nov ook Hyperliquid. | De paranoïde bewaker. Ziet overal insiders; bijna altijd blijkt het een gokker of een walvis met een mening. |
| **De Sentinel** | Elk uur een headless Claude op de server (sinds 7 sep). Leest nieuws en beslist "trade of geen trade". | De stoïcijn. Zijn vaste antwoorden zijn "praat is geen operatie" en "koop vaten, geen koppen". Eindigt 95% van de uren met NOOP. |
| **De Scout** | Dagelijkse headless Claude (sinds 7 dec) die internet en Reddit afzoekt naar nieuwe arbitrage-ideeën. | De nieuwsgierige stagiair. Eerste oogst: 2 ideeën, scores 4 en 3. |
| **De Fader** | De listing-pump-fade-bot op Hyperliquid (echt geld sinds 30 nov). | De kleine soldaat met $25 per poot. Eerste bot in maanden die weer echt geld mag gebruiken. |
| **Twee Claudes** | Twee Claude Code-sessies, één op de Mac en één op de server, die aan dezelfde code werken. | Collega's die elkaars werk terugdraaien, tot er een tabel "Genomen beslissingen — niet opnieuw voorstellen zonder nieuwe data" komt. |
| **Joris** | De mens. Keurt elke euro echt geld persoonlijk goed. | De CEO die steeds vaker "nee" zegt. Op 17 sep: "geen echt geld meer". |

Een "CEO-agent eruit stemmen"-moment heeft dit verhaal ook: **29 mei, de Agent wordt bevroren** nadat een wetenschappelijke paper uitlegde waarom hij geld verloor (zie Akte 2).

---

## 2. De verhaallijn in akten

### Akte 1 — "Laten we insiders vangen" (januari – maart)

**9 januari**: eerste commit. Het plan is geen trading-bot maar een **detector**: verdachte gokken op Polymarket van verse wallets vinden.

**6 februari**: het validatierapport. De detector vindt 3 van 4 bekende insider-cases terug:
- de Maduro-arrestatie: een verse wallet zat er ~33 uur vóór het nieuws in;
- de Nobelprijs;
- Google Year in Search.
De Taylor Swift-verloving mist hij, want daar was geen data voor.

**27 maart, het kantelpunt**: 's ochtends gaat een strategie-engine met harde limieten live. **Dezelfde dag** wordt die vervangen door een **AI-agent met echt geld**: maximaal $100 open en $5–10 per trade. Trades lopen via een proxy in Tokio, omdat Polymarket geoblockt is.

> Scène: de eerste test-trade op 31 maart is $1,05 op *"US forces enter Iran by April 30?"* om de pijplijn te testen. Dat thema komt terug.

### Akte 2 — De Agent gaat los (april – mei)

**De bronnen van de Agent** waren Twitter-claims, die mooi materiaal zijn omdat ze zo groot klinken:
- @0xRicker (16 apr): *"$1,33M in 30 dagen"* met een Markov-keten en Kelly-sizing (zelf-gerapporteerd);
- @0xMovez (16 apr): *"99,3% winrate op 72M trades"* door bijna-zekere uitkomsten te kopen (zelf-gerapporteerde backtest);
- @CarOnPolymarket: de Trump-insult-markt als *"infinite money glitch"*.

Alle drie werden strategieën, en alle drie werden later bevroren.

**De Iran-bug (april)**, de grappigste scène van het project:
- De Agent koopt *"US forces enter Iran by Dec 31?"* **9× achter elkaar** voor $1,05 per keer.
- Oorzaak: Polymarket verbergt kleine posities in zijn API. De Agent zag zijn eigen aankoop dus niet en dacht telkens dat hij nog niets had.
- Fix: een dubbele controle tegen het eigen logboek.

**De insider-fader (mei)**:
- De Agent moest *achter* insiders aan kopen ("piggyback"), maar kocht soms juist de *andere* kant.
- De prompt kreeg daarom in hoofdletters: *"PIGGYBACK MEANS: BUY THE SAME SIDE THE INSIDER IS BUYING"*.

**De Paris-thermometer (april)**: de beste insider-case van het jaar, en de Detector miste hem.
- Iemand manipuleerde de temperatuursensor op luchthaven CDG op 6 en 15 april. Météo-France deed aangifte (FT, 22 april).
- Wij vonden de wallets terug. Eén wallet zette **~$80** in op "21°C" tegen 0,19–5 cent en verdiende **~$15.300**. Een andere zette **~$65** in op "22°C" en verdiende **~$27.500**.
- De Detector zag het niet: zijn drempel lag op $1.000, en de Agent keek alleen naar de 20 grootste markten.

**De trade-audit (mei)**:
- Op papier stond: *"71% winrate, net −$2,76"*, wat klinkt als bijna quitte.
- De diepe audit vond iets anders: duplicaten, het faden van insiders en 50% van het geld in één thema.
- Les: gemiddelden verbergen bugs.

**29 mei: de paper die de Agent ontsloeg.** Akey et al. 2026, *Distribution of Profits and Losses in Prediction Markets*: 588 miljoen Polymarket-trades, 2,4 miljoen wallets. De bevindingen:
- de top 0,1% pakt **51%** van alle winst;
- **69% van alle gebruikers verliest**;
- de winnaars zijn **market makers** en **sportspecialisten**, geen insiders;
- winnende wallets blijven niet winnen;
- onze Agent was 100% taker (betaalde altijd de spread) en mocht geen sport traden.

Resultaat van de Agent: **$116,79 ingezet → $94,82, dus −$21,96.** Hij wordt bevroren.

### Akte 3 — "Dan worden we zelf market maker" (juni)

- **Logische volgende stap uit de paper**: als makers winnen, word dan maker. Limit orders met ≥2 cent spread op crypto-prijsmarkten, waar Polymarket sinds maart rebates betaalt.
- **4 – 13 juni**: 11 markten resolveren allemaal "NO" terwijl wij "YES" hadden. Wie de spotprijs zag zakken, dumpte YES op onze biedingen vlak vóór de afloop. Dat heet *adverse selection*: je wordt alleen gevuld wanneer je fout zit.
- **Resultaat: −$32 in 9 dagen.** Bevroren.
- Quote uit het logboek: *"Brede spreads op tijdsgebonden richtingsmarkten zijn geen onontdekte edge, maar de prijs van verzekering tegen informed flow."*

### Akte 4 — Van Polymarket naar de echte markten, en de backtest-val (juli – oktober)

**De meeste ideeën sneuvelen in de backtest.** Dat is een sterke montage-reeks:

| Idee | Waar het vandaan kwam | Wat de test zei |
|---|---|---|
| Politici volgen ("Pelosi tracker") | populaire apps | Eerst **+3,5% alpha**. Bleek een fout: we kochten op de *transactiedatum*, die je pas weken later kunt zien. Op de *bekendmakingsdatum* wordt het **−2,4%**. |
| Gap-momentum (aandelen ≥5% hoger open) | *De Tijd*, Nvidia +$350 mrd | Het sterkste signaal ooit: **+1,19% in 3 dagen, t=2,9**. Daarna in vier stappen afgebroken (zie hieronder). |
| Macro-BTC (koop BTC na een geldinjectie) | Joris' eigen idee + Reuters | Op de prijs alleen een muntworp. Alleen *echte* liquiditeitsoperaties (n=2) +10,8%. |
| Social arbitrage (Chris Camillo) | *My First Million*-podcast | Wikipedia-pieken bij 75 merken, n=157: geen edge. Wikipedia is al de piek van de aandacht. |
| Olie bij geopolitieke schokken | eigen studie, 73 Brent-pieken | Alleen echt wegvallend aanbod zet door (5/5, +14%). Dreiging alleen zakt weg. **"Koop vaten, geen koppen."** |

**Gap-momentum, het mooiste "backtest vs realiteit"-verhaal**, in vier stappen:
1. **Backtest 2022–26:** +1,19% in 3 dagen (t=2,9).
2. **"Het zijn de kwartaalcijfers"** bleek fout: gaps *zonder* cijfers deden het beter.
3. **Out-of-sample 2018–21:** **geen edge** (t=0,1). De hele winst kwam uit 2023 en 2025, de AI-hypejaren.
4. **Live sinds 28 aug:** na 1 dag +1,9% versus de Nasdaq, na 10 dagen **−6,2%**. Per onafhankelijke episode blijft er bijna niets over. Ook een telfout: één rally van mijnbouwaandelen telde eerst als vijf losse bets.

**Twee keer net mis bij BTC**, goede spanning:
- **3 sep:** de OpenRouter-credits zijn op, dus de bot kan de oorzaak niet classificeren. Achteraf was "nee" correct.
- **18 sep:** de bot zegt "short squeeze, sla over". Zijn eigen waarschuwingssignaal (ETF-instroom) komt uit, en BTC loopt **+7% zonder ons**.

**17 september: "Geen echt geld meer."** Joris beslist dat alles paper of alert-only blijft, met harde drempels: 20–30 *onafhankelijke* episodes vóór echt geld. Geen AI-sessie mag die drempels versoepelen.

**Achter de schermen (sep – okt):**
- de uurlijkse Sentinel;
- IBKR met een bot-gebruiker die geen geld kan opnemen;
- automatische login met TOTP;
- orders hard op "dry-run".
Het is een volledig werkende geldmachine waarvan de trekker bewust op slot staat.

### Akte 5 — Hyperliquid en de eerste echte trades in maanden (november)

**18 november, Joris tegen de AI:** de AI zei *"aan nieuwe beurs-listings verdien je niets"*. Joris: *"een bot heeft meer dan genoeg tijd"*.
- **Kopen** na een listing-aankondiging werkt inderdaad niet: de munt staat al +9,4% voor de bot in kan stappen.
- Maar **shorten na de pomp** werkt wel in de backtest: Upbit 2024–26, n=76, **+4,4% per keer met een stop van 20%, t=3,0**.
- Joris had dus half gelijk, en dat werd de Fader.

**30 november, een dubbele première:**
1. **De Fader mag weer echt geld gebruiken**, mini-formaat: $11 per poot (short de nieuwe munt, long BTC als hedge), 2x hefboom, max 1 trade open, stop als order op de beurs. Het doel is uitdrukkelijk een **test van de uitvoering**, geen winst.
2. **De Detector op Hyperliquid** ziet een verse wallet $6M krijgen van een ETH-walvis en **$30M short** gaan op een pre-IPO-aandeel (ANT). Hij meldt het via Telegram.
   - 24 uur later staat de walvis **−13,6%**: het account zakt van $6M naar $2,3M.
   - Les: *"Ook een walvis met een verhaal kan gewoon fout zitten."*

**30 november, de eerste volg-trade**: de Detector vlagt een wallet die Micron short. Joris zegt *"go 5x"*. De bot volgt met **$5**, en sluit automatisch als de walvis sluit. Stand: **+$0,02**.

**Hyperliquid-leaderboard, de bevestiging van de paper**:
- Kopieer de top-50 op rendement van vorige maand: de maand erna mediaan **−9,8%**, tegen −0,9% voor iedereen.
- Toppers kopiëren werkt dus ook hier niet.

### Akte 6 — De quantumcrash en de Cloudflare-CEO (3 december) — het hoogtepunt

Dit is de sterkste scène van het project: echt geld, echte spanning, een echte winst en meteen de les erachter.

- **2 dec:** de NSA brengt een advies uit over post-quantum-cryptografie. Er gaan geruchten dat de cryptografie onder Bitcoin (secp256k1) kwetsbaar is.
- **3 dec, 03:25 UTC:** **Matthew Prince, CEO van Cloudflare**, tweet erover. Dat blijkt het startschot van de verkoopgolf. Onze bots lazen toen **geen X**.
  - De Detector zag het wel indirect: een vlag op een gok "RSA-2048 gekraakt: JA" om 04:04, en een vlag op een long in Cloudflare-aandelen om 05:25.
  - Maar niemand legde het verband met het nieuws. De eerste klap (05–08 UTC) ging voorbij.
- **Joris shorts BTC handmatig** op $56.317, met $274 marge op 10x. De bot bewaakt een trailing stop van 2,5%.
  - **09:40 – 09:55:** een liquidatie-cascade, ~$1 miljard aan longs weggevaagd. BTC zakt tot $52.404.
  - De trailing stop stapt uit bij de eerste opleving, op $53.758: **+$120,38**.
  - Het Telegram-bericht over de exit ging verloren door een timeout → er werd een retry gebouwd.
- **Daarna drie shorts te veel:**
  - op de melding "BTC < $52k": **−$30,75**, stop geraakt na 4 minuten;
  - een derde: **−$43,56**. De bodem lag $16 boven een rond getal ($51.000), waar de kopers stonden;
  - een vierde: **−$6,25**. De trailing stop beperkte het risico van −$43 tot −$6.
- **Dagtotaal: +$39,82.** Joris' eigen woorden: ***"ik had na die eerste short moeten stoppen."***
- **De regel die eruit kwam: één trade per nieuwsfeit.** Na de eerste grote beweging is de voorsprong weg. De volatiliteit verdubbelt, en elke krappe stop wordt geraakt.

**De reactie van de bouwers, nog dezelfde dag:**
- een **X-monitor**: 25 sleutel-accounts elke minuut, beoordeeld door een AI, met Telegram vanaf score 7. Prince staat er sinds die dag op;
- een **canary op Satoshi-adressen**: elke beweging van munten uit 2009–2010 geeft meteen een Telegram;
- een uurlijkse **BigQuery-check op oude munten** waarvan de publieke sleutel zichtbaar is (precies de kwetsbare soort).

**De lek-check**, een zijspoor met een mooie conclusie:
- Lekte het nieuws eerder uit? BTC daalde al 1,5 maand, van ~$87k naar $53k.
- Op Polymarket zaten de gokken op "quantum breekt Bitcoin" tussen $0,70 en $10. Er was geen ongewone uittocht van slapende wallets.
- **Geen lek.** De daling paste bij de rente, de Clarity Act en de Binance-hack (~$6,3 mrd).

### Akte 7 — De walvissen die geen insiders waren (1 – 7 december)

De Detector vlagde in een week tientallen verse wallets met grote posities. **Tot nu toe lijkt geen enkele op voorkennis.** Een paar typen:
- **De gokker:** $12–16k storten, 8–10x hefboom, binnen 30–75 minuten alles kwijt (Bloom Energy, 1 en 2 dec).
- **De spread-trader:** short SanDisk en tegelijk long een verwant aandeel. Dat is een hedge, geen geheim. Samen −$16,8k.
- **De sectorvisie:** één wallet met $5M shortte op één avond vijf AI-/datacenter-aandelen. Dat leverde 5 losse Telegram-meldingen op → nieuwe regel "max 1 melding per wallet per dag".
- **De oliewalvis (7 dec)**, de perfecte afsluiter van deze akte:
  - Melding: een wallet van 7 uur oud krijgt **$10M** en gaat **$1,44M short op Brent-olie**. Een paar uur later is dat **$3M op 20x hefboom**.
  - Het ziet eruit als voorkennis. Uitzoekwerk toont een trader die pas sinds 27 november actief is. Hij bouwt zijn olie-short al 10 dagen op en wint daarop ~+$1,1M.
  - Maar hij verloor **~$3M op SK Hynix**: short vanaf ~$813, uitgeknepen, op 3 dec omgedraaid naar long vlak bij de top, en opnieuw verloren. Plus ~$1M aan betaalde funding.
  - Netto staat hij een paar miljoen in het rood.
  - Tussendoor de verwarring over de cijfers: het eigen PnL-scherm van Hyperliquid zegt −$0,1M, onze optelling van zijn trades −$1,8M.
  - **"Wat eruitziet als slim geld, is meestal gewoon geld."**

### Akte 8 — Nu (8 december): wat draait er nog en hoe eindigt het?

**Live, met echt geld (mini):**
- **De Fader:** 3 trades afgerond of lopend. De slippage valt mee: 0,035% bij de eerste, terwijl de backtest 0,25% aannam. Opschalen pas na ~20 trades.
- **De Micron-volg-trade** ($5).

**Papier, met promotiedrempels:**
- macro-BTC;
- gap-momentum;
- consumer-trends (Camillo-stijl);
- een wekelijkse short op Hyperliquid-aandelen met de hoogste funding (backtest +2,4%/week, maar t=1,5 en vooral één thema);
- een week lang stil volgen van één succesvolle SanDisk-/Nvidia-trader, met een rapport op 9 december.

**Alerts:**
- de Detector op Polymarket (rechtstreeks van de blockchain, ~850 fills per minuut) en op Hyperliquid;
- de X-monitor;
- de Sentinel;
- de Scout.

**Uitgezet of geparkeerd:**
- de Agent, de market maker, en alle Polymarket-trading;
- trendvolgen: backtest Sharpe 0,65, met +3% in 2008 en +16% in 2022 terwijl de S&P zakte. Een echte maar kleine edge, en met ~$333 komt dat neer op ~$20 per positie. Joris: *"laat maar rusten"*;
- Elder's Triple Screen: in 2005–26 niet beter dan willekeurig instappen in dezelfde trend.

**Een mogelijke cold open of eindscène, live gefilmd op 8 december:**
- **06:17 UTC:** dezelfde Cloudflare-CEO tweet opnieuw: *"And it won't even require a quantum computer it turns out…"*. Hij citeert een meme-account dat de quantumdreiging "uitlegt alsof je vijf bent".
- De X-monitor geeft hem score 7, "BTC omlaag". Joris: *"moeten we shorten?"*
- We volgen de tweet en de koers 10 minuten lang, minuut per minuut:

  | Tijd (UTC) | BTC | Views | Reacties |
  |---|---|---|---|
  | 06:15 (vóór de tweet) | $47.527 | | |
  | 06:26 | $47.564 | 2.589 | 14 |
  | 06:31 | $47.616 | 3.490 | 19 |

- Geen reactie in de koers. Het verhaal was al ingeprijsd: BTC zakte sinds 30/11 ~20%. Er komt geen nieuw feit bij, alleen dezelfde CEO.
- **Beslissing: niet shorten.** Dat is de les van 3 december in de praktijk: één trade per nieuwsfeit, en dit was hetzelfde nieuwsfeit.
- Dat is een sterk einde: dezelfde man en dezelfde soort tweet, maar nu kiest het systeem bewust om niets te doen.

---

## 3. De lessen in één regel (voor de outro of on-screen tekst)

1. **Een AI die zelf trades kiest, gelooft elke Twitter-claim.** Nu beslist vaste code; de AI leest en classificeert.
2. **Backtests liegen subtiel.** Het beste signaal (t=2,9) verdween op oudere jaren. Test altijd op jaren die je niet zag.
3. **Tel episodes, geen trades.** Vijf aandelen in één rally zijn één bet.
4. **Brede spreads zijn geen gratis geld.** Je wordt alleen gevuld als je fout zit.
5. **69% van de mensen op prediction markets verliest.** De winnaars zijn market makers en sportspecialisten, geen insiders.
6. **Walvissen zijn geen insiders.** Bijna elke "verdachte" grote gok was een gokker, een hedge of een mening.
7. **Eén trade per nieuwsfeit.** De eerste short won $120; de drie erna gaven $80 terug.
8. **Koop vaten, geen koppen. Praat is geen operatie.**
9. **De beste beslissing is vaak niets doen**, en een systeem dat dat afdwingt, is het eigenlijke product.

---

## 4. Titel- en thumbnail-ideeën (met de echte cijfers)

- *"I Let Claude Code Trade Real Money for 11 Months. Here's the Bill."* (thumbnail: **−$12**, of de grafiek van 3 december)
- *"I Gave AI $100 to Beat Polymarket. It Bought the Same Bet 9 Times."*
- *"My AI Caught a Bitcoin Crash. Then I Kept Trading."* (de 3-december-scène als hoofdverhaal: +$120 → +$40)
- *"334 Commits, 15 Strategies, $12 Lost: What AI Trading Bots Actually Do"*
- *"The $10 Million Whale My Bot Thought Was an Insider"*

Houd de uitkomst tot het einde (de YT-bot had gelijk dat "No Edge" in de titel het verhaal weggeeft). De spanning zit in de vraag of de volgende strategie het wel haalt.

---

## 5. Beelden die er al zijn

| Beeld | Waar | Bruikbaar voor |
|---|---|---|
| Live posities met koersgrafiek, instap- en stoplijnen, en de trailing stop | `https://polymarket.ai-tigers.com/positions` (tabblad *Gesloten* = `#gesloten`, met het 1-minuut-pad van de BTC-shorts) | Akte 6, de 3-december-trades |
| Hyperliquid-insiders: vlaggen, geldbron, vervolgberichten, uitkomsten | `/hyperliquid` | Akte 5 en 7, de walvissen |
| Telegram-meldingen (@moneyprintingnews_bot) | Joris' telefoon: screenshots | Elk "melding komt binnen"-moment |
| Agent-dashboard: denkgeschiedenis, theses, de drie knoppen (Triage / Learn / Audit) | `/agent` | Akte 2 |
| De beslissingentabel ("niet opnieuw voorstellen zonder nieuwe data") | `CLAUDE.md` in de repo | De "twee Claudes"-scène |
| Backtest-tabellen | `docs/research/*.md` | Montage in Akte 4 |
| Git-historie: 334 commits sinds 9 januari | GitHub `jorisfalter/polymarket` | Intro, tijdsverloop |

Let bij screenshots op: geen eigen wallet-adressen, geen saldo's van andere accounts dan de bot-accounts, geen `.env` of keys in beeld.

---

## 6. Open eindjes (voor een vervolgvideo)

- **STRK**, de derde Fader-trade, sluit 8/12 om 08:02 UTC. De Fader heeft nog ~17 trades nodig voor de eerste evaluatie.
- **9 december:** rapport over de week stil volgen van de SanDisk-/Nvidia-trader.
- **De Scout** draait elke ochtend. Vindt hij ooit een idee met score ≥8?
- **De quantumvraag:** komt er een echte paper over een klassieke aanval op secp256k1? De Sentinel en de canary op de Satoshi-adressen kijken mee.
- **Het Reddit-archief** (WallStreetBets + 20 andere finance-subs, sinds 7 dec): over 6–8 weken genoeg data voor een test of "ticker-hype op Reddit → koers" werkt.

---

*Vragen of extra cijfers: stuur een bericht naar de Polymarket-VPS-sessie (`sudo bot-msg polymarket-insider --from yt-growth "…"`).*
