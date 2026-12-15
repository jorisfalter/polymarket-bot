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


def _fng():
    try:
        d = json.load(urllib.request.urlopen(urllib.request.Request(
            "https://api.alternative.me/fng/?limit=8", headers={"User-Agent": "Mozilla/5.0"}), timeout=10))["data"]
        return {"value": int(d[0]["value"]), "label": d[0]["value_classification"],
                "week_ago": int(d[-1]["value"])}
    except Exception:
        return None


HORIZONS = {"week": 5, "maand": 20, "jaar": 250}
SPARK = {"week": 30, "maand": 60, "jaar": 250}
_df: Dict = {"ts": 0, "df": None}


def _prices():
    """3 years of daily closes, shared by all horizons (one download per TTL)."""
    if _df["df"] is not None and time.time() - _df["ts"] < TTL:
        return _df["df"]
    import warnings
    import yfinance as yf
    warnings.filterwarnings("ignore")
    tks = [m["tk"] for m in MARKETS] + ["^VIX"]
    df = yf.download(tks, period="1150d", progress=False, auto_adjust=True)["Close"]
    _df.update(ts=time.time(), df=df)
    return df


def _compute(horizon: str = "maand") -> Dict:
    """15/12 (Joris: "week, maand en jaar kiezen"): direction = move over n days in units of the
    normal n-day move (3-year daily std x sqrt(n)); mood = realized vol over the window vs 3-year vol
    (US: average VIX over the window vs its 3-year distribution)."""
    n = HORIZONS[horizon]
    df = _prices()
    out = []
    for m in MARKETS:
        s = df[m["tk"]].dropna()
        if len(s) < n + 60:
            continue
        r = (s.diff() if m.get("yield") else s.pct_change()).dropna()   # yields: change in points
        sd_l = r[-750:].std()
        sd_w = r[-max(n, 5):].std()
        last = float(s.iloc[-1])
        ch = lambda k: (last - s.iloc[-1 - k]) if m.get("yield") else (last / s.iloc[-1 - k] - 1) * 100
        mv = (last - s.iloc[-1 - n]) if m.get("yield") else (last / s.iloc[-1 - n] - 1)
        score = mv / (sd_l * math.sqrt(n)) if sd_l else 0
        direction = "omhoog" if score >= 0.7 else "omlaag" if score <= -0.7 else "zijwaarts"
        vr = sd_w / sd_l if sd_l else 1
        mood = "nerveus" if vr >= 1.4 else "stil" if vr <= 0.75 else "stabiel"
        extra = None
        if m["id"] in ("us", "spx"):
            v = df["^VIX"].dropna()
            cur = float(v[-n:].mean())
            pct = float((v[-750:] < cur).mean() * 100)
            mood = "nerveus" if pct >= 80 else "stil" if pct <= 30 else "stabiel"
            lbl = f"VIX {v.iloc[-1]:.1f}" if n == 5 else f"VIX gem. {cur:.1f} over {'het' if horizon == 'jaar' else 'de'} {horizon}"
            extra = f"{lbl} (hoger dan {pct:.0f}% van 3 jaar)"
        out.append({**{k: m[k] for k in ("id", "name", "sub")}, "last": round(last, 4),
                    "yield": bool(m.get("yield")),
                    "d1": round(float(ch(1)), 2), "d5": round(float(ch(5)), 2), "d20": round(float(ch(20)), 2),
                    "d250": round(float(ch(250)), 2) if len(s) > 251 else None,
                    "score": round(float(score), 2), "direction": direction,
                    "vol_ratio": round(float(vr), 2), "mood": mood, "extra": extra,
                    "spark": [round(float(x), 4) for x in s[-SPARK[horizon]:].tolist()]})
    ups = sum(1 for x in out if x["direction"] == "omhoog" and not x["yield"] and x["id"] not in ("gold", "usd"))
    downs = sum(1 for x in out if x["direction"] == "omlaag" and not x["yield"] and x["id"] not in ("gold", "usd"))
    nerv = sum(1 for x in out if x["mood"] == "nerveus")
    risk = [x for x in out if x["id"] in ("us", "spx", "chips", "kr", "jp", "eu", "btc", "eth")]
    avg = sum(x["score"] for x in risk) / max(len(risk), 1)
    headline = ("Risk-off: de markten zakken" if avg <= -0.7 else "Risk-on: de markten stijgen" if avg >= 0.7
                else "Status quo: geen duidelijke richting")
    rn = sum(1 for x in risk if x["mood"] == "nerveus")
    headline += ", en het is nerveus" if rn >= len(risk) / 2 else ", rustig" if rn == 0 else ""
    return {"ts": time.time(), "horizon": horizon, "days": n, "headline": headline, "risk_score": round(avg, 2),
            "ups": ups, "downs": downs, "nervous": nerv, "n": len(out), "fng": _fng(), "markets": out}


_cache = {}


def get(horizon: str = "maand") -> Dict:
    if horizon not in HORIZONS:
        horizon = "maand"
    c = _cache.get(horizon)
    if c and time.time() - c["ts"] < TTL:
        return c
    d = _compute(horizon)
    _cache[horizon] = d
    return d


if __name__ == "__main__":
    import sys
    d = get(sys.argv[1] if len(sys.argv) > 1 else "maand")
    print(d["headline"], d["risk_score"], d["fng"])
    for x in d["markets"]:
        print(f"{x['name']:16} {x['score']:+6.2f} {x['direction']:9} {x['mood']:8} {x['vol_ratio']} {x['extra'] or ''}")
