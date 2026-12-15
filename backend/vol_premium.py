"""Sell fear when it is expensive: PAPER only (no orders, no Telegram).

Joris 2026-12-15 ("is er een optie om te wedden op stabiliteit?" -> "ok, doen").
Volatility risk premium: the VIX (price of S&P insurance) was above the realized vol of the next
21 days 77-86% of the time in 2006-26, also when the VIX was high (top 20%: VIX 25-33 vs 20-29 realized).
Cheapest way to hold that with small money: SVXY (-0.5x short VIX futures, IBKR, max loss = stake).
SVXY since 2018 (the -0.5x version), 20 trading days held:
  VIX in top 20% of its 3 years  avg +2.9%  median +5.2%  69% positive  worst -48%   (498 overlapping days)
  other days                     avg +0.7%  median +2.2%  61% positive  worst -61%
  whole period +115% with a -62% drawdown; Feb-Mar 2020 -58% in a month. Pennies before a steamroller.

Rule: at the US close, if the VIX is in the top 20% of the previous 750 trading days and no episode
is open -> paper long SVXY at the close; exit after 20 trading days at the close. d5/d10/d20, the
worst close during the hold and SPY over the same window are logged. One episode at a time, so
every episode is independent. Real money only if Joris decides so, after enough episodes.
Journal: data/vol_premium.jsonl (ENTER / EXIT).
"""
import json
import statistics as S
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

from loguru import logger

J = Path(__file__).resolve().parent.parent / "data" / "vol_premium.jsonl"
PCT = 0.80
HOLD = 20
LOOKBACK = 750


def _read() -> List[Dict]:
    try:
        return [json.loads(l) for l in J.read_text().splitlines() if l.strip()]
    except FileNotFoundError:
        return []


def _append(rec: Dict):
    rec["ts"] = datetime.now(timezone.utc).isoformat()
    J.parent.mkdir(parents=True, exist_ok=True)
    with J.open("a") as f:
        f.write(json.dumps(rec) + "\n")


def run_cycle():
    import warnings
    import yfinance as yf
    warnings.filterwarnings("ignore")
    p = yf.download(["^VIX", "SVXY", "SPY"], period="1200d", progress=False, auto_adjust=True)["Close"].dropna()
    if len(p) < LOOKBACK + 2:
        return
    sv, vix, spy = p["SVXY"], p["^VIX"], p["SPY"]
    dates = [str(d.date()) for d in p.index]
    rows = _read()
    exits = {r["id"] for r in rows if r["event"] == "EXIT"}
    opn = [r for r in rows if r["event"] == "ENTER" and r["id"] not in exits]
    # exit first, so a new episode can start on the exit day's close
    for e in opn:
        if e["date"] not in dates:
            continue
        i = dates.index(e["date"])
        if i + HOLD < len(p):
            win = sv.iloc[i:i + HOLD + 1]
            out = {"event": "EXIT", "id": e["id"], "exit_date": dates[i + HOLD],
                   "worst_pct": round((float(win.min()) / e["entry"] - 1) * 100, 2),
                   "spy_pct": round((float(spy.iloc[i + HOLD]) / e["spy"] - 1) * 100, 2),
                   "vix_exit": round(float(vix.iloc[i + HOLD]), 2)}
            for h in (5, 10, HOLD):
                out[f"d{h}"] = round((float(sv.iloc[i + h]) / e["entry"] - 1) * 100, 2)
            _append(out)
            exits.add(e["id"])
            logger.info(f"vol_premium: paper EXIT {e['id']} d20 {out['d20']:+.2f}% (worst {out['worst_pct']:+.1f}%)")
    if any(r["event"] == "ENTER" and r["id"] not in exits for r in _read()):
        return
    last = len(p) - 1
    hist = vix.iloc[last - LOOKBACK:last]
    pct = float((hist < vix.iloc[last]).mean())
    if pct < PCT:
        return
    if any(r["event"] == "ENTER" and r["date"] == dates[last] for r in rows):
        return
    rec = {"event": "ENTER", "id": f"SVXY:{dates[last]}", "date": dates[last], "entry": round(float(sv.iloc[last]), 4),
           "vix": round(float(vix.iloc[last]), 2), "vix_pct": round(pct * 100, 1), "spy": round(float(spy.iloc[last]), 4)}
    _append(rec)
    logger.info(f"vol_premium: paper ENTER {rec['id']} SVXY {rec['entry']} (VIX {rec['vix']}, {rec['vix_pct']}th pct)")


def get_status() -> Dict:
    rows = _read()
    ex = {r["id"]: r for r in rows if r["event"] == "EXIT"}
    en = [r for r in rows if r["event"] == "ENTER"]
    d20 = [ex[e["id"]][f"d{HOLD}"] for e in en if e["id"] in ex]
    return {"open": [e for e in en if e["id"] not in ex], "closed": [dict(e, **ex[e["id"]]) for e in en if e["id"] in ex],
            "n_closed": len(d20), "avg_d20": round(S.mean(d20), 2) if d20 else None,
            "win_rate": round(sum(v > 0 for v in d20) / len(d20), 2) if d20 else None,
            "backtest": "SVXY 2018-26, VIX top 20%: d20 avg +2.9%, median +5.2%, 69% positive, worst -48%"}


def weekly_line() -> str:
    st = get_status()
    t = f"• Angst verkopen (papier, SVXY): {st['n_closed']} afgerekend"
    if st["n_closed"]:
        t += f", gem. {st['avg_d20']:+.1f}% na 20d ({int(st['win_rate'] * 100)}% raak; backtest +2,9%)"
    if st["open"]:
        o = st["open"][-1]
        t += f", open sinds {o['date']} op {o['entry']} (VIX {o['vix']})"
    return t


if __name__ == "__main__":
    run_cycle()
    print(json.dumps(get_status(), indent=1))
