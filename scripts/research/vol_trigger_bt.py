"""Volatility triggers on Hyperliquid markets: after a sudden move, follow it or fade it?

Joris 2026-12-08: "wat ik zoek zijn triggers van volatility, in elke markt beschikbaar op hyperliquid,
en daar snel op handelen". Part 1 (this script): crypto perps, Binance USDT-M 5m klines
(data.binance.vision monthly zips) as the long-history proxy for the same coins on Hyperliquid.

Trigger (per coin, 5m bars):
  r15 = log return over the last 15 min (3 bars)
  sig = std of 5m log returns over the previous 3 days (shifted, no look-ahead) * sqrt(3)
  fire when |r15| >= K * sig and |r15| >= MIN_MOVE; cooldown 4h per coin.
Entry: close of the NEXT 5m bar (~5 min latency). Direction d = sign(r15).
Outcome: follow return d * (P[t+h]/P[entry] - 1) at 15m / 1h / 4h / 24h. Fade = -follow.
Cost 0.10% round trip charged to either side. For alts also excess vs BTC over the same window.
Market-wide = >= 5 coins fire in the same 15-min window (counted as one cluster for the t-stat).
Halves: 2024-06..2025-08 vs 2025-09..2026-11.
"""
import io
import json
import os
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor

import httpx
import numpy as np
import pandas as pd

CACHE = "/tmp/vtcache"
MONTHS = pd.period_range("2024-06", "2026-11", freq="M")
HL_TO_BN = {"kPEPE": "1000PEPE", "kSHIB": "1000SHIB", "kBONK": "1000BONK", "kFLOKI": "1000FLOKI"}
K_LIST = (4, 6)
MIN_MOVE = 0.01
COOLDOWN = 48  # bars = 4h
H = {"15m": 3, "1h": 12, "4h": 48, "24h": 288}
COST = 0.001
SPLIT = pd.Timestamp("2025-09-01")


def fetch(sym, per):
    os.makedirs(CACHE, exist_ok=True)
    fn = f"{CACHE}/{sym}-{per}.pkl"
    if os.path.exists(fn):
        return pd.read_pickle(fn)
    url = f"https://data.binance.vision/data/futures/um/monthly/klines/{sym}/5m/{sym}-5m-{per}.zip"
    try:
        r = httpx.get(url, timeout=60)
        if r.status_code != 200:
            return None
        z = zipfile.ZipFile(io.BytesIO(r.content))
        raw = z.read(z.namelist()[0]).decode()
        first = raw.split("\n", 1)[0]
        df = pd.read_csv(io.StringIO(raw), header=0 if first.startswith("open_time") else None)
        df = df.iloc[:, [0, 4, 7]]
        df.columns = ["t", "c", "qv"]
        df["t"] = pd.to_datetime(df["t"], unit="ms")
        df = df.astype({"c": float, "qv": float})
        df.to_pickle(fn)
        return df
    except Exception as e:
        print("fetch fail", sym, per, e, file=sys.stderr)
        return None


def load(sym):
    with ThreadPoolExecutor(8) as ex:
        parts = [p for p in ex.map(lambda p: fetch(sym, str(p)), MONTHS) if p is not None]
    if not parts:
        return None
    df = pd.concat(parts).drop_duplicates("t").set_index("t").sort_index()
    df = df[~df.index.duplicated()]
    return df.asfreq("5min").ffill()


def events(df, btc, coin):
    c = df["c"]
    lr = np.log(c).diff()
    sig = (lr.rolling(864, min_periods=600).std() * np.sqrt(3)).shift(3)
    r15 = np.log(c / c.shift(3))
    vol15 = df["qv"].rolling(3).sum()
    vmed = vol15.rolling(864, min_periods=600).median().shift(3)
    cv, idx = c.values, c.index
    bv = btc.reindex(idx).values if btc is not None else None
    out = []
    for K in K_LIST:
        z = (r15.abs() / sig).values
        hit = np.where((z >= K) & (r15.abs().values >= MIN_MOVE))[0]
        last = -10**9
        for i in hit:
            if i - last < COOLDOWN or i + 1 + 288 >= len(cv):
                continue
            last = i
            d = 1 if r15.values[i] > 0 else -1
            e = i + 1
            rec = {"coin": coin, "K": K, "t": idx[i], "d": d, "move": float(r15.values[i]), "z": float(z[i]),
                   "vratio": float(vol15.values[i] / vmed.values[i]) if vmed.values[i] > 0 else np.nan}
            for hn, h in H.items():
                f = d * (cv[e + h] / cv[e] - 1)
                rec[f"f_{hn}"] = f
                if bv is not None and coin != "BTC":
                    rec[f"x_{hn}"] = d * ((cv[e + h] / cv[e] - 1) - (bv[e + h] / bv[e] - 1))
            out.append(rec)
    return out


def tstat(df, col):
    """t-stat with one observation per 15-min window (market-wide bursts count once)."""
    g = df.groupby(df["t"].dt.floor("15min"))[col].mean()
    if len(g) < 3:
        return np.nan, len(g)
    return g.mean() / (g.std(ddof=1) / np.sqrt(len(g))), len(g)


def report(ev, label):
    print(f"\n=== {label}: n={len(ev)} ===")
    if not len(ev):
        return
    for hn in H:
        col = f"f_{hn}"
        m = ev[col].mean()
        t, ng = tstat(ev, col)
        fol = m - COST
        fad = -m - COST
        line = f"  {hn:>4s}  follow {fol*100:+.2f}%  fade {fad*100:+.2f}%  (gross {m*100:+.2f}%, t={t:+.1f}, clusters={ng}, follow wins {np.mean(ev[col] > COST)*100:.0f}%)"
        if f"x_{hn}" in ev and ev[f"x_{hn}"].notna().any():
            xm = ev[f"x_{hn}"].mean()
            xt, _ = tstat(ev.dropna(subset=[f"x_{hn}"]), f"x_{hn}")
            line += f"  | vs BTC {xm*100:+.2f}% t={xt:+.1f}"
        print(line)


def main():
    m = httpx.post("https://api.hyperliquid.xyz/info", json={"type": "metaAndAssetCtxs"}, timeout=20).json()
    ranked = sorted(((float(c["dayNtlVlm"]), u["name"]) for u, c in zip(m[0]["universe"], m[1])
                     if not u.get("isDelisted") and ":" not in u["name"]), reverse=True)
    coins = [n for _, n in ranked[:int(sys.argv[1]) if len(sys.argv) > 1 else 60]]
    btc = load("BTCUSDT")["c"]
    allev = []
    for coin in coins:
        sym = HL_TO_BN.get(coin, coin) + "USDT"
        df = btc.to_frame("c").assign(qv=load("BTCUSDT")["qv"]) if coin == "BTC" else load(sym)
        if df is None or len(df) < 20000:
            print("skip", coin, file=sys.stderr)
            continue
        ev = events(df, btc, coin)
        allev += ev
        print(f"{coin}: {len(df)} bars, {sum(1 for e in ev if e['K']==4)} triggers K=4", file=sys.stderr)
    ev = pd.DataFrame(allev)
    ev.to_pickle("/tmp/vt_events.pkl")
    win = ev.groupby([ev["K"], ev["t"].dt.floor("15min")])["coin"].transform("count")
    ev["wide"] = win >= 5
    ev["group"] = np.where(ev["coin"].isin(["BTC", "ETH"]), "BTC/ETH", "alts")
    for K in K_LIST:
        e = ev[ev["K"] == K]
        print(f"\n################ K = {K} (move >= {K}x normal 15-min swing, >= {MIN_MOVE*100:.0f}%) ################")
        print(f"coins with data: {e['coin'].nunique()}, triggers {len(e)}, per coin per month ≈ {len(e)/e['coin'].nunique()/len(MONTHS):.1f}")
        report(e, "all")
        for g in ("BTC/ETH", "alts"):
            report(e[e["group"] == g], g)
        report(e[~e["wide"]], "solo moves (one coin, < 5 coins at once)")
        report(e[e["wide"]], "market-wide bursts (>= 5 coins in the same 15 min)")
        report(e[e["d"] == 1], "up moves")
        report(e[e["d"] == -1], "down moves")
        report(e[e["vratio"] >= 5], "with volume >= 5x normal")
        report(e[e["vratio"] < 5], "with volume < 5x normal")
        report(e[e["t"] < SPLIT], "first half 2024-06..2025-08")
        report(e[e["t"] >= SPLIT], "second half 2025-09..2026-11")


if __name__ == "__main__":
    main()
