# Bedrijfsnieuws met een "duidelijke richting": drift na de eerste reactie? (2026-12-08)

Joris 2026-12-08: *"we hebben een hoop bedrijven, daar moet toch een case voor zijn, eg het Jensen verhaal"*. Script: `scripts/research/sec_event_study.py`.

## De aanleiding: Nvidia / Huang (uitgelekt za 8 nov 2026)

NVDA $186,3 (vr 6/11) → $178,4 (ma, −4,2%) → $168,6 (di, −5,5%) → $130,9 op 7/12 (−30%), terwijl QQQ −2% deed. Short op maandagavond, na de eerste klap: ~+27% beter dan de markt. De daling kwam in een **cascade van vervolgnieuws**: board-onderzoek, uitgestelde 10-Q, material weakness, Korea-hack, Senaatshoorzitting. Eén geval.

## Systematische test: SEC-meldingen die slecht nieuws mechanisch markeren

1.000 grootste US-bedrijven (SEC-tickerlijst), 2016-2026, eerste melding per bedrijf per 60 dagen. Reactie = slot d−1 → slot d+1 (excess vs SPY); drift = slot d+1 → d+1+N handelsdagen (excess vs SPY). Een short op het slot van d+1 verdient −drift.

| Soort | n | Eerste reactie | d5 | d20 | d60 |
|---|---|---|---|---|---|
| Te laat met cijfers (NT 10-Q/10-K) | 96 | −1,1% | +1,4% | +1,1% | +1,7% |
| ↳ eerste reactie ≤ −5% | 14 | −11,9% | **+9,0%** (med +1,6%) | +6,7% | +12,1% |
| Cijfers ingetrokken (8-K 4.02) | 38 | −0,3% | +1,2% | −1,0% | +1,7% |
| ↳ eerste reactie ≤ −5% | 6 | −10,2% | −1,8% | **−12,6% (t=−3,1)** | −13,0% |
| Accountantswissel (8-K 4.01) | 128 | +0,5% | +0,6% | +1,2% | +4,1% |
| Cyberaanval (8-K 1.05, sinds 2023) | 17 | −2,1% | −1,1% | −3,4% | +1,1% |
| **Alle soorten, eerste reactie ≤ −5%** | 32 | −11,3% | +3,2% (med −0,4%) | +2,0% (med −4,6%) | +4,8% (med −6,7%) |

## Conclusie

- **Geen regel.** Bij grote bedrijven zijn zulke meldingen zeldzaam (n = 6-128 in 11 jaar) en de richting erna wisselt. Na een eerste klap van ≥5% is het **gemiddelde** een terugveer (+3 tot +5%), maar de **mediaan** daalt verder (−5 tot −7%): een paar grote opleving-uitschieters tegenover veel aandelen die blijven zakken. Dat is niet voorspelbaar zonder te weten *waarom*.
- Alleen "cijfers ingetrokken + grote eerste klap" lijkt door te zakken (−12,6% in 20 dagen, t=−3,1), maar dat zijn **6 gevallen**.
- Nvidia's −30% kwam niet uit één melding maar uit een **reeks vervolgfeiten**. Dat is een oordeelsvraag ("komt er meer?"), geen mechanisch signaal. Zelfde patroon als olie (alleen echt wegvallend aanbod zet door) en BTC (alleen echte operaties).
- **Gevolg voor de event-trader**: bedrijfsnieuws alleen als oordeel-lane (sentinel stelt voor, klein, papier tot er een track record is), niet als automatische regel. Een grotere dataset (nieuws-archief zoals GDELT, schandalen/onderzoeken per bedrijf) kan dit later scherper maken.
