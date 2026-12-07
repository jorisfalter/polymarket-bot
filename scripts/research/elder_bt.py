"""Backtest Alexander Elder's Triple Screen (+ Impulse) on daily data, Elder's default parameters.

Screen 1 (tide): weekly MACD-histogram (12,26,9) rising -> long only; falling -> short only.
Screen 2 (wave): 2-day EMA of Force Index (close-diff * volume) < 0 in an uptrend (pullback) -> long setup;
                 > 0 in a downtrend -> short setup.
Screen 3 (entry): buy stop at the setup day's high (sell stop at its low), valid the next day only.
Stop: lowest low of the setup day and the day before (mirror for shorts).
Exit: weekly tide turns against us (checked on the close), stop hit, or max 20 trading days.
Impulse filter (variant): no long when the daily Impulse is red (EMA13 and MACD-hist both falling),
                          no short when green.
Costs: 0.10% per side (stocks/ETFs), 0.10% crypto.
Controls: (a) random entry on a day where the tide is up (same hold distribution) -> does screens 2+3
add anything over screen 1 alone? (b) buy and hold.
In-sample 2005-2016, out-of-sample 2017-2026 (no parameter was tuned; defaults from the book).
"""
import json
import sys

import numpy as np
import pandas as pd
import yfinance as yf

STOCKS = ["QQQ", "SPY", "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "AVGO", "AMD", "MU", "NFLX",
          "ORCL", "CRM", "ADBE", "INTC", "CSCO", "QCOM", "TXN", "JPM", "XOM", "UNH", "COST", "HD", "PANW",
          "GE", "BA", "WMT", "KO", "PFE", "CAT"]
CRYPTO = ["BTC-USD", "ETH-USD"]
COST = 0.001
MAXHOLD = 20
SPLIT = "2017-01-01"
rng = np.random.default_rng(7)


def ema(s, n):
    return s.ewm(span=n, adjust=False).mean()


def macd_hist(c):
    m = ema(c, 12) - ema(c, 26)
    return m - ema(m, 9)


def prep(d):
    d = d.dropna().copy()
    wk = d["Close"].resample("W-FRI").last().dropna()
    wh = macd_hist(wk)
    tide = np.sign(wh.diff())  # +1 rising, -1 falling
    # weekly value known only after the week closes: shift one week, then forward-fill onto days
    d["tide"] = tide.shift(1).reindex(d.index, method="ffill")
    fi = d["Close"].diff() * d["Volume"]
    d["fi2"] = ema(fi, 2)
    e13 = ema(d["Close"], 13)
    h = macd_hist(d["Close"])
    d["imp"] = np.where((e13.diff() > 0) & (h.diff() > 0), 1, np.where((e13.diff() < 0) & (h.diff() < 0), -1, 0))
    return d


def trades(d, impulse=False, side_ok=(1, -1)):
    out = []
    o, h, l, c = (d[k].values for k in ("Open", "High", "Low", "Close"))
    tide, fi2, imp, idx = d["tide"].values, d["fi2"].values, d["imp"].values, d.index
    i, n = 30, len(d)
    while i < n - 2:
        t = tide[i]
        side = 0
        if t == 1 and fi2[i] < 0 and 1 in side_ok and not (impulse and imp[i] == -1):
            side = 1
        elif t == -1 and fi2[i] > 0 and -1 in side_ok and not (impulse and imp[i] == 1):
            side = -1
        if not side:
            i += 1
            continue
        j = i + 1  # entry day: stop order at setup high/low
        if side == 1 and h[j] > h[i]:
            entry = max(o[j], h[i])
            stop = min(l[i], l[i - 1])
        elif side == -1 and l[j] < l[i]:
            entry = min(o[j], l[i])
            stop = max(h[i], h[i - 1])
        else:
            i += 1
            continue
        k, exitp = j, None
        while True:
            if k > j:  # stop on later days (entry day: assume stop not hit, slight optimism, noted)
                if side == 1 and l[k] <= stop:
                    exitp = min(o[k], stop); break
                if side == -1 and h[k] >= stop:
                    exitp = max(o[k], stop); break
            if tide[k] == -side or k - j >= MAXHOLD or k == n - 1:
                exitp = c[k]; break
            k += 1
        r = side * (exitp / entry - 1) - 2 * COST
        out.append({"date": idx[j], "side": side, "ret": r, "hold": k - j})
        i = k + 1
    return out


def random_ctrl(d, real, side):
    """Random entries on days with the same tide, same hold lengths, exit at close (no stop)."""
    days = np.where(d["tide"].values == side)[0]
    days = days[(days > 30) & (days < len(d) - MAXHOLD - 2)]
    c = d["Close"].values
    out = []
    for t in real:
        if t["side"] != side or not len(days):
            continue
        a = rng.choice(days)
        b = min(a + max(t["hold"], 1), len(d) - 1)
        out.append({"date": d.index[a], "ret": side * (c[b] / c[a] - 1) - 2 * COST})
    return out


def stats(rows, label):
    if not rows:
        return f"{label:44s} n=0"
    r = np.array([x["ret"] for x in rows])
    t = r.mean() / (r.std(ddof=1) / np.sqrt(len(r))) if len(r) > 1 else 0
    return (f"{label:44s} n={len(r):5d} gem={r.mean()*100:+.2f}% med={np.median(r)*100:+.2f}% "
            f"win={np.mean(r > 0)*100:.0f}% t={t:+.1f}")


def main():
    res = {}
    for group, tick in (("stocks", STOCKS), ("crypto", CRYPTO)):
        allt = {"ts": [], "ts_imp": [], "ctrl_long": [], "ctrl_short": []}
        bh = []
        for tk in tick:
            d = yf.download(tk, start="2005-01-01", progress=False, auto_adjust=True)
            if isinstance(d.columns, pd.MultiIndex):
                d.columns = d.columns.get_level_values(0)
            if len(d) < 300:
                continue
            d = prep(d)
            for lab, imp in (("ts", False), ("ts_imp", True)):
                tr = trades(d, impulse=imp)
                for x in tr:
                    x["tk"] = tk
                allt[lab] += tr
            base = allt["ts"][-len(trades(d)):] if trades(d) else []
            allt["ctrl_long"] += random_ctrl(d, base, 1)
            allt["ctrl_short"] += random_ctrl(d, base, -1)
            for per, sl in (("IS", d[:SPLIT]), ("OOS", d[SPLIT:])):
                if len(sl) > 50:
                    yrs = (sl.index[-1] - sl.index[0]).days / 365.25
                    bh.append((per, tk, (sl["Close"].iloc[-1] / sl["Close"].iloc[0]) ** (1 / yrs) - 1))
        print(f"\n===== {group.upper()} ({len(tick)} tickers), kosten {COST*100:.2f}%/kant =====")
        for per, lo, hi in (("in-sample 2005-16", "2000", SPLIT), ("out-of-sample 2017-26", SPLIT, "2100")):
            print(f"-- {per}")
            sel = lambda rows, s=None: [x for x in rows if lo <= str(x["date"])[:10] < hi and (s is None or x.get("side", s) == s)]
            for s, nm in ((1, "LONG"), (-1, "SHORT")):
                print(stats(sel(allt["ts"], s), f"Triple Screen {nm}"))
                print(stats(sel(allt["ts_imp"], s), f"Triple Screen + Impulse {nm}"))
                print(stats(sel(allt["ctrl_long" if s == 1 else "ctrl_short"]), f"  controle: willekeurig in zelfde trend {nm}"))
            b = [x[2] for x in bh if x[0] == ("IS" if lo == "2000" else "OOS")]
            if b:
                print(f"{'buy & hold (gem. per jaar)':44s} {np.mean(b)*100:+.1f}%/j")
        # yearly breakdown long, stocks
        yr = {}
        for x in allt["ts"]:
            if x["side"] == 1:
                yr.setdefault(str(x["date"])[:4], []).append(x["ret"])
        print("LONG per jaar: " + " ".join(f"{y}:{np.mean(v)*100:+.1f}%" for y, v in sorted(yr.items())))
        hold = np.mean([x["hold"] for x in allt["ts"]]) if allt["ts"] else 0
        print(f"gem. houdduur {hold:.1f} dagen; trades/ticker/jaar ≈ {len(allt['ts'])/len(tick)/20:.1f}")


if __name__ == "__main__":
    main()
