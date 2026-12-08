"""Gold after world events (Joris 2026-12-08: "en goud als klasse?").
(a) all gold spike days >= |2.5%| since 2008 (GC=F): does the move continue over 1/5/10 days?
(b) curated events by type (dates of the first trading session that could react; Sunday news -> Monday):
    entry = close of that first session (we are never in before the news), drift d1/d5/d10 from there,
    plus the reaction itself (close before -> close of first session)."""
import numpy as np
import pandas as pd
import yfinance as yf

EVENTS = {
    "war/geopolitical shock": ["2014-03-03", "2017-04-07", "2019-09-16", "2020-01-03", "2020-01-08", "2022-02-24",
                               "2023-10-09", "2024-04-15", "2024-10-01", "2025-06-13", "2025-06-23"],
    "monetary operation (QE, facility, emergency cut)": ["2008-11-25", "2009-03-18", "2010-11-03", "2012-09-13",
                               "2019-10-11", "2020-03-16", "2020-03-23", "2022-09-28", "2023-03-13"],
    "tightening shock (hawkish surprise, taper)": ["2013-05-22", "2013-06-19", "2022-06-15", "2022-09-21", "2024-12-18"],
    "financial stress / crash day": ["2008-09-15", "2010-05-06", "2011-08-08", "2015-08-24", "2020-03-09", "2020-03-12",
                               "2024-08-05", "2025-04-03", "2025-04-07"],
}


def main():
    g = yf.download("GC=F", start="2007-06-01", progress=False, auto_adjust=True)["Close"].squeeze().dropna()
    r = g.pct_change()
    print("(a) gold spike days since 2008")
    for lab, sel in (("up >= +2.5%", r >= 0.025), ("down <= -2.5%", r <= -0.025)):
        idx = [g.index.get_loc(d) for d in r[sel].index if g.index.get_loc(d) + 10 < len(g)]
        for n in (1, 5, 10):
            fw = np.array([g.iloc[i + n] / g.iloc[i] - 1 for i in idx]) * (1 if "up" in lab else -1)
            t = fw.mean() / (fw.std(ddof=1) / np.sqrt(len(fw)))
            print(f"  {lab:14s} n={len(idx):3d}  follow d{n:<2d} {fw.mean()*100:+.2f}%  med {np.median(fw)*100:+.2f}%  win {np.mean(fw>0)*100:.0f}%  t={t:+.1f}")
    print("\n(b) curated events: reaction day, then drift from the close of that day")
    for typ, ds in EVENTS.items():
        rows = []
        for d in ds:
            i = g.index.searchsorted(pd.Timestamp(d))
            if i < 1 or i + 10 >= len(g):
                continue
            rows.append({"date": g.index[i].date(), "react": g.iloc[i] / g.iloc[i - 1] - 1,
                         **{f"d{n}": g.iloc[i + n] / g.iloc[i] - 1 for n in (1, 5, 10)}})
        df = pd.DataFrame(rows)
        print(f"\n== {typ} (n={len(df)}) ==  reactie {df.react.mean()*100:+.2f}%  d1 {df.d1.mean()*100:+.2f}%  "
              f"d5 {df.d5.mean()*100:+.2f}%  d10 {df.d10.mean()*100:+.2f}%  (d10 > 0: {np.mean(df.d10 > 0)*100:.0f}%)")
        for x in df.itertuples():
            print(f"   {x.date}  reactie {x.react*100:+.1f}%  d5 {x.d5*100:+.1f}%  d10 {x.d10*100:+.1f}%")


if __name__ == "__main__":
    main()
