# Trendvolgen (time-series momentum) op HL-macromarkten (2026-12-07)

Aanleiding: FT "Quant hedge funds reap big gains from global bond sell-off" (Graham Tactical Trend
+31%, Aspect +21%, Winton +17,5% YTD 2026; US10Y 4% -> 5,3%). Joris: "ok doe maar" (backtest).
Script `scripts/research/tsmom_bt.py`. Standaardregels (Moskowitz-Ooi-Pedersen 2012), niets getuned:
teken van 12-maandsrendement, 40% doel-vol per markt / N, portefeuille ~10% vol, maandelijks
herbalanceren, 0,05% kosten op turnover. 15 ETF-proxies voor HL-markten (IEF, TLT, GLD, SLV, USO,
CPER, UNG, FXE, FXY, FXB, SPY, QQQ, EWJ, EWY, BTC).

| | rendement/j | vol | Sharpe | max DD | corr SPY |
|---|---|---|---|---|---|
| 2008-2016 | +3,7% | 10,2% | 0,37 | −14% | −0,07 |
| 2017-2026 | +9,3% | 10,4% | 0,89 | −19% | +0,19 |
| alles | +6,7% | 10,3% | 0,65 | −19% | +0,06 |

Per jaar: 2008 +3 (SPY −31), 2022 +16 (SPY −18), 2017 +27, 2020 +22, 2024 +15, 2025 +19, 2026 +4;
verliesjaren 2009 −5, 2016 −10, 2018 −7, 2021 −2. Variant 1/3/12m: iets zwakker (Sharpe 0,53).

**Lezing:** werkt, maar bescheiden (Sharpe ~0,6, in lijn met de literatuur) en vooral als buffer in
crisisjaren (2008, 2022). Geen snel geld; jaren met verlies horen erbij. De grote CTA-winsten van 2026
haalt deze simpele versie niet (+4%).

**Praktisch op HL:** 15 posities met $333 = ~$20 per positie, rond de HL-minimumorder ($10); funding
betalen op longs (meestal positief), ontvangen op shorts. ETF-proxies ≠ HL-perps (fondskosten,
roll in USO/UNG). Volgende stap als Joris wil: papieren lane met maandelijkse herbalancering op de
HL-markten zelf.

## Besluit 2026-12-07

Joris: "nee, laat maar rusten, gewoon documenteren". Geen papieren lane en geen live-strategie. Heropenen kan als er meer kapitaal is: bij ~$333 komt dat neer op ~$20 per positie, en dan wegen de funding en de minimale ordergrootte te zwaar. Script en resultaten blijven staan als referentie.
