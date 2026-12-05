# Shorten op Hyperliquid: is er een kans omdat het vroeger moeilijk was? (2026-12-05)

Vraag van Joris: shorten was op gewone beurzen technisch moeilijk (lenen, leenkosten, beursuren).
Hyperliquid maakt het makkelijk. Zijn er kansen die mensen kennen maar niet nemen door frictie?
Literatuur: Miller 1977 / "limits to arbitrage": waar shorten duur is, blijven aandelen te duur.

## 1. Leenkosten IBKR vs Hyperliquid (snapshot 5/12)
Bron: IBKR publiek bestand `ftp://ftp2.interactivebrokers.com/usa.txt` (user `shortstock`, geen
wachtwoord; kolom FEERATE = %/jaar). 136 van de 185 HIP-3-markten gematcht op ticker.
- Bijna alles kost **0,3-1,5%/jaar** om te lenen. Enkel kleine namen zijn duurder (USAR 13%, BOT 14%,
  DRV 24%, SNXX 7%), met bijna geen volume op Hyperliquid.
- **Conclusie: de echt moeilijk te shorten aandelen (50-100% leenkost) staan niet op Hyperliquid.**
  Het idee "goedkoop shorten wat elders duur is" heeft weinig ruimte.
- Let op ticker-botsingen: xyz:GOLD = goud (niet Gold.com), xyz:ANT = Anthropic pre-IPO, xyz:JPY = yen.

## 2. Funding: shorts krijgen betaald
Op Hyperliquid zitten handelaars vooral long met hefboom, dus funding is meestal positief
(longs betalen shorts). 30-daags gemiddelde, per jaar: IonQ +35%, Quantinuum +32%, SNXX +28%,
PANW +22%, IREN +19-25%, SOXL +14-31%; grote namen ~5-7%. Op een gewone beurs betaal je als short 0,3%.

## 3. Backtest: hoge funding → slechtere week erna?
44 meest verhandelde xyz-aandelen (grondstoffen, FX, indexen, pre-IPO eruit), 200 dagen, dagkoersen
+ uurlijkse funding. Elke week: sorteer op gemiddelde funding vorige 7 dagen, kijk de 7 dagen erna,
excess vs xyz:XYZ100. Short = −excess + verdiende funding. Script: scratchpad `fund_bt.py`, `fund_an.py`.

| tercile (funding vorige week) | n | excess week erna | funding verdiend |
|---|---|---|---|
| laagste (~2%/j) | 346 | −0,21% (t −0,4) | −0,02% |
| midden (~8%/j) | 337 | −0,16% (t −0,3) | +0,17% |
| hoogste (~16%/j) | 323 | **−2,14%** (t −2,8) | +0,28% |

Short hoogste tercile, gehedged, incl. funding: **+2,4%/week** gemiddeld, mediaan +2,9%.

**Maar, eerlijk:**
- Per week als één portefeuille (de juiste toets, want aandelen in dezelfde week bewegen samen):
  n=26 weken, +2,4%, **t=1,5**, 17/26 weken winst. Niet significant.
- De winst komt vooral uit één thema: geheugen/chips (SNDK, SNXX = 2x SNDK, KIOXIA, SOXL) + NBIS, RKLB.
  Zonder de grootste bijdrager blijft het wel positief (+2,0%/week).
- Funding ≥30%/jaar (n=48) of ≥60% (n=9): **geen** effect. Het verband is dus niet "hoe hoger hoe beter".
- Selectiebias: de lijst is gekozen op het volume van vandaag.
- 26 weken, één regime (AI/chip-rally en terugval in nov-dec 2026).

**Conclusie:** veelbelovend maar niet bewezen. Volgende stap = papieren test vooruit (geen echt geld),
promotie pas bij ≥20 weken live-papier in de buurt van de backtest.
