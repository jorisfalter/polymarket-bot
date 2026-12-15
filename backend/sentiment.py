"""Market mood meter (Joris 15/12: "een soort sentimentmeter: omhoog, omlaag, status quo; nerveus, stabiel, stil").

Per market, from daily closes (yfinance, cached 15 min):
  direction  = 20-day return in units of its own normal 20-day move (daily std x sqrt(20), 1y):
               >= +0.7 omhoog, <= -0.7 omlaag, else zijwaarts
  mood       = 20-day realized vol vs its 1-year vol: >= 1.4 nerveus, <= 0.75 stil, else stabiel
               (US stocks use the VIX percentile instead: >= 80th nerveus, <= 30th stil)
Plus crypto Fear & Greed (alternative.me). Display only; no alerts, no trades.
"""
import json
import math
import time
import urllib.request
from typing import Dict, List

MARKETS: List[Dict] = [
    {"id": "us", "name": "Aandelen VS", "tk": "QQQ", "sub": "Nasdaq-100"},
    {"id": "spx", "name": "Brede markt VS", "tk": "SPY", "sub": "S&P 500"},
    {"id": "chips", "name": "Chips", "tk": "SMH", "sub": "halfgeleiders"},
    {"id": "kr", "name": "Korea", "tk": "^KS11", "sub": "Kospi"},
    {"id": "jp", "name": "Japan", "tk": "^N225", "sub": "Nikkei"},
    {"id": "eu", "name": "Europa", "tk": "^STOXX50E", "sub": "Euro Stoxx 50"},
    {"id": "btc", "name": "Bitcoin", "tk": "BTC-USD", "sub": "BTC"},
    {"id": "eth", "name": "Ether", "tk": "ETH-USD", "sub": "ETH"},
    {"id": "oil", "name": "Olie", "tk": "CL=F", "sub": "WTI"},
    {"id": "gold", "name": "Goud", "tk": "GC=F", "sub": "goud"},
    {"id": "rates", "name": "Rente VS 10j", "tk": "^TNX", "sub": "omhoog = rente stijgt", "yield": True},
    {"id": "usd", "name": "Dollar", "tk": "DX-Y.NYB", "sub": "dollarindex"},
]
TTL = 900
_cache: Dict = {"ts": 0, "data": None}


def _fng():
    try:
        d = json.load(urllib.request.urlopen(urllib.request.Request(
            "https://api.alternative.me/fng/?limit=8", headers={"User-Agent": "Mozilla/5.0"}), timeout=10))["data"]
        return {"value": int(d[0]["value"]), "label": d[0]["value_classification"],
                "week_ago": int(d[-1]["value"])}
    except Exception:
        return None


def _compute() -> Dict:
    import warnings
    import yfinance as yf
    warnings.filterwarnings("ignore")
    tks = [m["tk"] for m in MARKETS] + ["^VIX"]
    df = yf.download(tks, period="400d", progress=False, auto_adjust=True)["Close"]
    out = []
    for m in MARKETS:
        s = df[m["tk"]].dropna()
        if len(s) < 120:
            continue
        r = s.diff() if m.get("yield") else s.pct_change()   # yields: change in points, not %
        r = r.dropna()
        sd_y = r[-252:].std()
        sd_20 = r[-20:].std()
        last = float(s.iloc[-1])
        ch = lambda n: (last - s.iloc[-1 - n]) if m.get("yield") else (last / s.iloc[-1 - n] - 1) * 100
        move20 = (last - s.iloc[-21]) if m.get("yield") else (last / s.iloc[-21] - 1)
        score = move20 / (sd_y * math.sqrt(20)) if sd_y else 0
        direction = "omhoog" if score >= 0.7 else "omlaag" if score <= -0.7 else "zijwaarts"
        vr = sd_20 / sd_y if sd_y else 1
        mood = "nerveus" if vr >= 1.4 else "stil" if vr <= 0.75 else "stabiel"
        extra = None
        if m["id"] in ("us", "spx"):
            v = df["^VIX"].dropna()
            pct = float((v[-252:] < v.iloc[-1]).mean() * 100)
            mood = "nerveus" if pct >= 80 else "stil" if pct <= 30 else "stabiel"
            extra = f"VIX {v.iloc[-1]:.1f} (hoger dan {pct:.0f}% van het jaar)"
        out.append({**{k: m[k] for k in ("id", "name", "sub")}, "last": round(last, 4),
                    "yield": bool(m.get("yield")),
                    "d1": round(float(ch(1)), 2), "d5": round(float(ch(5)), 2), "d20": round(float(ch(20)), 2),
                    "score": round(float(score), 2), "direction": direction,
                    "vol_ratio": round(float(vr), 2), "mood": mood, "extra": extra,
                    "spark": [round(float(x), 4) for x in s[-60:].tolist()]})
    ups = sum(1 for x in out if x["direction"] == "omhoog" and not x["yield"] and x["id"] not in ("gold", "usd"))
    downs = sum(1 for x in out if x["direction"] == "omlaag" and not x["yield"] and x["id"] not in ("gold", "usd"))
    nerv = sum(1 for x in out if x["mood"] == "nerveus")
    risk = [x for x in out if x["id"] in ("us", "spx", "chips", "kr", "jp", "eu", "btc", "eth")]
    avg = sum(x["score"] for x in risk) / max(len(risk), 1)
    headline = ("Risk-off: de markten zakken" if avg <= -0.7 else "Risk-on: de markten stijgen" if avg >= 0.7
                else "Status quo: geen duidelijke richting")
    rn = sum(1 for x in risk if x["mood"] == "nerveus")
    headline += ", en het is nerveus" if rn >= len(risk) / 2 else ", rustig" if rn == 0 else ""
    return {"ts": time.time(), "headline": headline, "risk_score": round(avg, 2), "ups": ups, "downs": downs,
            "nervous": nerv, "n": len(out), "fng": _fng(), "markets": out}


def get() -> Dict:
    if _cache["data"] and time.time() - _cache["ts"] < TTL:
        return _cache["data"]
    d = _compute()
    _cache.update(ts=time.time(), data=d)
    return d


if __name__ == "__main__":
    d = get()
    print(d["headline"], d["risk_score"], d["fng"])
    for x in d["markets"]:
        print(f"{x['name']:16} {x['d20']:+7.2f} {x['direction']:9} {x['mood']:8} {x['vol_ratio']} {x['extra'] or ''}")
