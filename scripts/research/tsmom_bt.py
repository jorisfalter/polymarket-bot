"""Time-series momentum (trend following, Moskowitz-Ooi-Pedersen 2012) on macro markets that
Hyperliquid lists (bonds, gold, silver, oil, copper, natgas, FX, equity indexes, BTC).

Joris 2026-12-07 after the FT piece "Quant hedge funds reap big gains from global bond sell-off".
Standard rules, nothing tuned:
- signal per asset = sign of its past-12-month return (variant: average sign of 1, 3, 12 months)
- weight = signal * (target 40% vol per asset / asset's 60-day realised vol), divided by N assets,
  then the whole portfolio scaled so its ex-ante vol ~ 10%/yr (cap 3x gross)
- monthly rebalance, cost 0.05% of turnover
Data: ETFs (total return incl. roll cost, cleaner than yfinance =F continuous futures).
Halves: 2008-2016 and 2017-2026.
"""
import numpy as np
import pandas as pd
import yfinance as yf

ASSETS = {  # ETF proxy -> HL market
    "IEF": "US10Y", "TLT": "US30Y", "GLD": "GOLD", "SLV": "SILVER", "USO": "CL (WTI)", "CPER": "COPPER",
    "UNG": "NATGAS", "FXE": "EUR", "FXY": "JPY", "FXB": "GBP", "SPY": "SP500", "QQQ": "XYZ100",
    "EWJ": "JP225/EWJ", "EWY": "KR200/EWY", "BTC-USD": "BTC",
}
COST = 0.0005


def main():
    px = {}
    for tk in ASSETS:
        d = yf.download(tk, start="2006-01-01", progress=False, auto_adjust=True)
        if isinstance(d.columns, pd.MultiIndex):
            d.columns = d.columns.get_level_values(0)
        px[tk] = d["Close"]
    px = pd.DataFrame(px).ffill()
    px = px[px.index.dayofweek < 5]  # BTC trades weekends; keep ETF vol estimates clean
    ret = px.pct_change()
    vol = ret.rolling(60).std() * np.sqrt(252)
    me = px.resample("M").last()
    for name, sigf in (("12m", lambda m: np.sign(m.pct_change(12))),
                       ("1/3/12m", lambda m: (np.sign(m.pct_change(1)) + np.sign(m.pct_change(3)) + np.sign(m.pct_change(12))) / 3)):
        sig = sigf(me)
        w = (sig * (0.40 / vol.resample("M").last())).div(sig.notna().sum(axis=1), axis=0)
        # daily weights held through the next month
        wd = w.reindex(ret.index, method="ffill").shift(1)
        port = (wd * ret).sum(axis=1, min_count=1)
        # scale to ~10% vol using trailing 1y realised vol of the unscaled portfolio (no look-ahead)
        sc = (0.10 / (port.rolling(252).std() * np.sqrt(252))).clip(upper=3).shift(1)
        sc_m = sc.resample("M").last().reindex(ret.index, method="ffill").shift(1)
        wd2 = wd.mul(sc_m, axis=0)
        gross = (wd2 * ret).sum(axis=1, min_count=1)
        turn = wd2.diff().abs().sum(axis=1)
        net = (gross - turn * COST).dropna()
        net = net[net.index >= "2008-01-01"]
        print(f"\n===== TSMOM {name} (15 macro-markten, doel 10% vol, kosten {COST*100:.2f}%) =====")
        spy = ret["SPY"].reindex(net.index)
        for lab, a, b in (("2008-2016", "2008", "2017"), ("2017-2026", "2017", "2027"), ("alles", "2008", "2027")):
            r = net[(net.index >= a) & (net.index < b)]
            ann = (1 + r).prod() ** (252 / len(r)) - 1
            v = r.std() * np.sqrt(252)
            eq = (1 + r).cumprod()
            dd = (eq / eq.cummax() - 1).min()
            c = r.corr(spy[(spy.index >= a) & (spy.index < b)])
            print(f"{lab:10s} rendement {ann*100:+.1f}%/j  vol {v*100:.1f}%  Sharpe {ann/v:.2f}  max drawdown {dd*100:.0f}%  corr SPY {c:+.2f}")
        yr = (1 + net).groupby(net.index.year).prod() - 1
        spy_y = (1 + spy).groupby(spy.index.year).prod() - 1
        print("per jaar (TSMOM / SPY): " + " ".join(f"{y}:{v*100:+.0f}/{spy_y[y]*100:+.0f}" for y, v in yr.items()))
        if name == "12m":
            last = sig.iloc[-1].dropna()
            print("huidige stand (12m): " + ", ".join(f"{ASSETS[k]} {'LONG' if v > 0 else 'SHORT'}" for k, v in last.items()))


if __name__ == "__main__":
    main()
