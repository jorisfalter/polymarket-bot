"""Buy-the-3-sigma-dip: PAPER only (no orders, no Telegram).

Joris 2026-12-13 ("ok bouwen maar"). Backtest 2010-26 on 10 markets (QQQ, SPY, SMH, Kospi, EWY,
Nikkei, Taiex, NVDA, MU, AMD): a daily drop of >= 3x the 60-day daily std, bought at that close:
  all years  n=307  d1 +0.1%  d5 +0.1%  (nothing)
  2025-26    n=47   d1 +1.7%  d5 +2.0%  61% positive, t(weekly clusters)=2.3
So only the current regime looks good; that is how gap-momentum looked before it failed live.
This lane tests it forward. Promotion only by Joris, earliest after ~20 independent episodes.

Runs weekdays 07:00 UTC (after the Asian close) and 21:30 UTC (after the US close).
- Entry = close of the drop day (same as the backtest; the markets are closed when we detect it).
  The Hyperliquid mark at detection is logged too, to see what a real fill would have cost.
- Exit after 5 trading days at the close; d1/d3 logged on the way.
- One episode per ticker per 5 trading days (as in the backtest).
Journal: data/dip_buy.jsonl (ENTER / EXIT).
"""
import json
import statistics as S
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

import httpx
from loguru import logger

J = Path(__file__).resolve().parent.parent / "data" / "dip_buy.jsonl"
SIGMA = 3.0
HOLD = 5
# yfinance ticker -> closest Hyperliquid market (for the logged mark only)
MARKETS = {"QQQ": "xyz:XYZ100", "SPY": "xyz:SP500", "SMH": "xyz:SMH", "^KS11": "xyz:KR200", "EWY": "xyz:EWY",
           "^N225": "xyz:JP225", "^TWII": "xyz:EWT", "NVDA": "xyz:NVDA", "MU": "xyz:MU", "AMD": "xyz:AMD"}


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


def _hl_mark(coin: str):
    try:
        m = httpx.post("https://api.hyperliquid.xyz/info", json={"type": "allMids", "dex": coin.split(":")[0]},
                       timeout=10).json()
        return float(m[coin]) if coin in m else None
    except Exception:
        return None


def run_cycle():
    import yfinance as yf
    p = yf.download(list(MARKETS), period="200d", progress=False, auto_adjust=True)["Close"]
    rows = _read()
    exits = {r["id"] for r in rows if r["event"] == "EXIT"}
    for tk in MARKETS:
        s = p[tk].dropna()
        if len(s) < 70:
            continue
        r = s.pct_change()
        sd = r.rolling(60).std().shift(1)
        dates = [str(d.date()) for d in s.index]
        # entries: look at the last 3 bars so a missed run does not lose an event
        for i in range(len(s) - 3, len(s)):
            if not (r.iloc[i] <= -SIGMA * sd.iloc[i]):
                continue
            prev = [x for x in rows if x["event"] == "ENTER" and x["ticker"] == tk]
            if any(x["date"] == dates[i] for x in prev):
                continue
            if prev and prev[-1]["date"] in dates and i - dates.index(prev[-1]["date"]) <= HOLD:
                continue
            rec = {"event": "ENTER", "id": f"{tk}:{dates[i]}", "ticker": tk, "date": dates[i],
                   "drop_pct": round(r.iloc[i] * 100, 2), "sigma": round(r.iloc[i] / sd.iloc[i], 1),
                   "entry": round(float(s.iloc[i]), 4), "hl_coin": MARKETS[tk], "hl_mark": _hl_mark(MARKETS[tk])}
            _append(rec)
            rows.append(rec)
            logger.info(f"dip_buy: paper ENTER {rec['id']} {rec['drop_pct']}% ({rec['sigma']} sigma)")
        # exits
        for e in [x for x in rows if x["event"] == "ENTER" and x["ticker"] == tk and x["id"] not in exits]:
            if e["date"] not in dates:
                continue
            i = dates.index(e["date"])
            if i + HOLD < len(s):
                out = {"event": "EXIT", "id": e["id"], "ticker": tk, "exit_date": dates[i + HOLD]}
                for h in (1, 3, HOLD):
                    out[f"d{h}"] = round((float(s.iloc[i + h]) / e["entry"] - 1) * 100, 2)
                _append(out)
                exits.add(e["id"])
                logger.info(f"dip_buy: paper EXIT {e['id']} d5 {out[f'd{HOLD}']:+.2f}%")


def get_status() -> Dict:
    rows = _read()
    ex = {r["id"]: r for r in rows if r["event"] == "EXIT"}
    en = [r for r in rows if r["event"] == "ENTER"]
    d5 = [ex[e["id"]][f"d{HOLD}"] for e in en if e["id"] in ex]
    return {"open": [e for e in en if e["id"] not in ex], "closed": [dict(e, **ex[e["id"]]) for e in en if e["id"] in ex],
            "n_closed": len(d5), "avg_d5": round(S.mean(d5), 2) if d5 else None,
            "win_rate": round(sum(v > 0 for v in d5) / len(d5), 2) if d5 else None,
            "backtest_2025_26": "+2.0% d5, 61% positive, n=47"}


def weekly_line() -> str:
    st = get_status()
    t = f"• Dip-kopen (papier): {st['n_closed']} afgerekend"
    if st["n_closed"]:
        t += f", gem. {st['avg_d5']:+.1f}% na 5d ({int(st['win_rate'] * 100)}% raak; backtest +2,0%)"
    if st["open"]:
        t += f", {len(st['open'])} open"
    return t


if __name__ == "__main__":
    run_cycle()
    print(json.dumps(get_status(), indent=1))
