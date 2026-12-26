# Relatieve waarde en marketmaking: scan (2026-12-25)

Vraag (Joris): "Denk als Jane Street, zoek opportunities". Dus niet voorspellen, maar hetzelfde ding met twee prijzen
zoeken, of betaald worden voor liquiditeit. Scripts: `scripts/js_scan/`. **`maker.py`, `pair.py` en `deep.py` laden de hele tape
(2-3 GB): eerst per dag herschrijven en met `ulimit -v 2000000` draaien.**

## Spoor: marketmaking op dunne HIP-3-markten (nog niet bewezen)
Tape 18-25/12, gemiddelde makermarge 5 min na de fill (alle makers samen):

| markt | volume/dag | marge bps | dagen positief | spread 25/12 |
|---|---|---|---|---|
| xyz:WULF | $235k | +42 | 8/8 | 148 bps |
| xyz:SMCI | $160k | +39 | 9/9 | 22 bps |
| xyz:COHR | $138k | +31 | 8/9 | 22 bps |
| io:TCNT | $229k | +21 | 6/6 | 52 bps |
| mkts:BVIV | $134k | +56 | 8/8 | 93 bps |

Grote markten (NVDA, GOLD, XYZ100): ~0 of negatief. Op de beste prijs staat vaak maar $20-$500.
Voorbehoud: de markten zijn op uitkomst gekozen uit 207; de middenprijs is geschat uit de laatste koop en verkoop, wat in dunne markten te
gunstig kan zijn; het is het gemiddelde van alle makers, niet wat een nieuwkomer krijgt; feestdagen. Toets: papier met het echte orderboek, fill alleen als
er door onze prijs heen wordt gehandeld.

## Afgevallen
- Diep quoten op io/para en afdekken op de xyz-tweeling, uitstappen als taker: -15 tot -58 bps per trade bij 5-40 bps afstand (fees aangenomen: 0,3 maker / 0,9 taker).
- Zelfde aandeel HL vs Binance (76 paren): drempel 0,5% netto -0,13%, 1% +0,06%, 2% +0,97% maar mediaan -0,09%, t=0,9. SNDK/SNXX hebben splitsprongen in de data.
  GigaDevice (-12 tot +13%) en OpenAI (+9%) zijn geen betrouwbare arbitrage: het gat blijft lang open; mogelijk ander contract, niet nagegaan.
- Funding-verschil HL vs Binance, 48 munten, 60 dagen: >=0,1%/dag, 3 dagen: +0,17% gemiddeld maar 26% raak; 7 dagen: -0,06%.
- Polymarket, alle uitkomsten samen kopen: laagste som 1,00, dus geen gratis geld (1000 events).
- Prijsweddenschappen op HL (HIP-4) apart getest: `hip4-outcome-pricing.md`. Sport tegen Polymarket is niet getest.
