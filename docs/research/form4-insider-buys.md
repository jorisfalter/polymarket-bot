# Bestuurders die hun eigen aandeel kopen (Form 4): geen edge voor volgers (2026-12-09)

**Vraag** (Joris: "het lijkt dat het enige wat lukt om te kopiëren de grote jongens zijn"): kopiëren faalde bij politici, het HL-leaderboard en Camillo, omdat de vertraging de voorsprong opeet. Bestuurders moeten hun aankopen binnen 2 werkdagen melden (Form 4). Verdient een volger daar nog op?

Script: `scripts/research/form4_insider_buys_bt.py`.

## Opzet
- **Data**: SEC Insider Transactions Data Sets 2016Q1-2026Q3.
- **Selectie**: aankopen op de beurs (code P) door officers of directors, ≥$10k, koers ≥$2. Dat zijn 79.031 meldingen over 6.568 bedrijven.
- **Instap**: slotkoers van de eerste handelsdag ná de meldingsdatum.
- **Meting**: rendement tegenover SPY en tegenover IWM (small caps). De t-stat rekent met weekgemiddelden.
- **Varianten**:
  - `single`: elke aankoop, max 1 per bedrijf per 30 dagen;
  - `big_exec`: CEO/CFO/President/Chair koopt ≥$100k;
  - `cluster`: ≥3 verschillende insiders binnen 10 dagen, max 1 per bedrijf per 60 dagen.
- **Bias in ons voordeel**: yfinance kent geen geschrapte tickers, dus failliete bedrijven vallen weg. De echte cijfers zijn dus nog iets slechter.

## Resultaat (rendement tegenover SPY, gemiddeld / mediaan)

| Variant | n | d20 | d60 | d120 | d120 t.o.v. IWM |
|---|---|---|---|---|---|
| single | 16.338 | −0,0% / −0,6% | −0,0% / −1,4% | −0,4% / −3,3% | +0,7% |
| big_exec | 3.279 | −0,2% / −0,5% | +0,1% / −1,9% | +0,3% / −4,3% | +1,5% |
| cluster (≥3) | 2.051 | −0,7% / −1,0% | +0,4% / −2,0% | −2,2% / −5,1% | −1,0% |

Per periode:
- **2016-2020** was licht positief: single d120 +3,2% (t=3,1), big_exec +6,2% (t=2,4), cluster +2,3% (t=1,6). Tegenover IWM blijft daar ongeveer +2% van over.
- **2021-2026** is negatief: single d120 −3,1% (t=−7,7), big_exec −4,0%, cluster −5,5%. Tegenover IWM ligt dat rond 0 tot −3%.

Het verschil tussen de periodes komt vooral van **small caps tegenover large caps**, niet van de insiders zelf. Tegenover IWM is het in beide periodes klein. Grote aankopen (≥$1M) en clusters doen het niet beter, eerder slechter. De medianen zijn overal negatief.

## Besluit
Geen strategie op Form 4-aankopen. De bekende "insiders kopen = goed"-anomalie uit oudere studies is sinds ~2021 verdwenen (veel apps volgen Form 4 live). Ze bestond ook vóór 2021 voor een volger nauwelijks, en zeker niet meer na kosten.

Samen met eerdere tests:

| Wie volgen | Doc |
|---|---|
| Politici | `CLAUDE.md` 2026-11-16 |
| HL-leaderboard | `hyperliquid-leaderboard-persistence.md` |
| Camillo | `camillo-social-arbitrage.md` |
| Insiders (dit document) | — |

Wie wie dan ook volgt na een publieke melding, verdient er niets meer op.
