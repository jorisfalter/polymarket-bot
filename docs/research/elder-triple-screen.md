# Elder Triple Screen / Impulse backtest (2026-12-07)

Vraag Joris: patroonherkenning uit "The New Trading for a Living" (Alexander Elder). Boekparameters,
niets getuned. Script `scripts/research/elder_bt.py` (yfinance, daily). Regels: weektrend =
MACD-histogram week stijgt/daalt; setup = 2-daags EMA Force Index tegen de trend in (pullback);
instap = stop-order boven/onder de high/low van de setupdag; stop = laagste low van 2 dagen;
exit = weektrend draait, stop, of 20 dagen. Kosten 0,10%/kant. Controle = willekeurige instap op een
dag met dezelfde weektrend en dezelfde houdduur. In-sample 2005-16, out-of-sample 2017-26.

## Aandelen (32 megacaps + QQQ/SPY)
| | in-sample | out-of-sample |
|---|---|---|
| Triple Screen long | +0,28%/trade (t 3,2) | +0,37% (t 3,8) |
| willekeurig in zelfde trend | +0,24% | +0,35% |
| + Impulse-filter long | +0,34% | +0,73% (t 4,5) |
| Triple Screen short | −0,52% | −0,57% |
Screens 2+3 voegen niets toe aan "long als de weektrend stijgt"; dat is gewoon de drift van
(overlevende) megacaps. Shorts verliezen. Win-rate 36%, mediaan −1,3%. Buy & hold +20%/j OOS wint.
Impulse-long OOS iets beter, in-sample niet: geen robuust verschil.

## Crypto (12 munten, pessimistische stop ook op instapdag)
OOS long +2,9%/trade (t 4,5) vs willekeurig in trend +1,7%; per maand t=2,3. Maar per jaar:
2017 +46,5%, 2020 +9%, 2021 +5,8%; **2022-2026: −1,4 / +1,2 / +3,4 / 0,0 / −0,2%**. De winst komt uit
bull-manias; de laatste vier jaar niets. Shorts ~0.

**Conclusie:** geen edge die we kunnen gebruiken. Het enige wat standhoudt is trendvolgen
(literatuur: time-series momentum), en dat zit al in de controle. Elders waarde = risicoregels
(2% per trade, 6% per maand) en het dagboek, niet de patronen.
