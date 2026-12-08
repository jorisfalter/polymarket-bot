"""Company news events that SEC filings mark mechanically: does the stock keep drifting after the first reaction?

Joris 2026-12-08 ("een hoop bedrijven, daar moet toch een case voor zijn, eg het Jensen verhaal"):
the Nvidia/Huang scandal (8 Nov 2026) fell 4-5% a day and kept sliding for weeks. Scandals themselves
are not in a database, but several bad-news classes are, via EDGAR:
  - NT 10-Q / NT 10-K: late filing notice (Nvidia filed one in Nov 2026)
  - 8-K Item 4.02: earlier financial statements can no longer be relied on (restatement)
  - 8-K Item 4.01: auditor change
  - 8-K Item 1.05: material cybersecurity incident (rule since Dec 2023)
Universe: the 1,000 largest US companies by SEC ticker list order (~market cap), 2016-2026.
First event per company per 60 days. Day 0 = filing date.
  reaction = close(d+1) / close(d-1) - 1        (covers filings after the close)
  drift_N  = close(d+1+N) / close(d+1) - 1, minus SPY over the same window (N = 5, 20, 60 trading days)
A trader who reads the filing/news and shorts at the close of d+1 earns -drift.
"""
import sys
import time

import httpx
import numpy as np
import pandas as pd
import yfinance as yf

sys.path.insert(0, "/app")
from backend.sec_data import SEC_USER_AGENT  # noqa: E402

H = {"User-Agent": SEC_USER_AGENT}
EFTS = "https://efts.sec.gov/LATEST/search-index"
CLASSES = {
    "late_filing (NT 10-Q/10-K)": {"q": "", "forms": "NT 10-Q,NT 10-K"},
    "restatement (8-K 4.02)": {"q": '"Item 4.02"', "forms": "8-K", "item": "4.02"},
    "auditor change (8-K 4.01)": {"q": '"Item 4.01"', "forms": "8-K", "item": "4.01"},
    "cyber incident (8-K 1.05)": {"q": '"Item 1.05"', "forms": "8-K", "item": "1.05"},
}
TOP_N = 1000


def efts(params):
    out, frm = [], 0
    while True:
        p = dict(params, **{"from": frm})
        for _ in range(4):
            try:
                r = httpx.get(EFTS, params=p, headers=H, timeout=30)
                if r.status_code == 200:
                    break
            except Exception:
                pass
            time.sleep(2)
        hits = r.json()["hits"]["hits"]
        out += [h["_source"] for h in hits]
        if len(hits) < 100 or frm >= 9900:
            return out
        frm += 100
        time.sleep(0.15)


def main():
    tick = httpx.get("https://www.sec.gov/files/company_tickers.json", headers=H, timeout=30).json()
    uni = {}
    for v in list(tick.values())[:TOP_N]:
        uni.setdefault(int(v["cik_str"]), v["ticker"].replace(".", "-"))
    events = []
    for cls, spec in CLASSES.items():
        for y in range(2016, 2027):
            src = efts({"q": spec["q"], "forms": spec["forms"], "dateRange": "custom",
                        "startdt": f"{y}-01-01", "enddt": f"{y}-12-31"})
            for s in src:
                if spec.get("item") and spec["item"] not in (s.get("items") or []):
                    continue
                for c in s.get("ciks", []):
                    if int(c) in uni:
                        events.append({"cls": cls, "cik": int(c), "tk": uni[int(c)], "date": s["file_date"]})
        print(cls, "raw hits in universe:", sum(1 for e in events if e["cls"] == cls), file=sys.stderr)
    ev = pd.DataFrame(events)
    ev["date"] = pd.to_datetime(ev["date"])
    ev = ev.sort_values("date")
    keep, last = [], {}
    for r in ev.itertuples():
        k = (r.cls, r.cik)
        if k in last and (r.date - last[k]).days < 60:
            continue
        last[k] = r.date
        keep.append(r._asdict())
    ev = pd.DataFrame(keep)
    tks = sorted(set(ev["tk"])) + ["SPY"]
    px = yf.download(tks, start="2015-11-01", progress=False, auto_adjust=True, threads=True)["Close"]
    spy = px["SPY"]
    rows = []
    for r in ev.itertuples():
        if r.tk not in px:
            continue
        s = px[r.tk].dropna()
        i = s.index.searchsorted(r.date)
        if i < 1 or i + 62 >= len(s):
            continue
        p0, p1 = s.iloc[i - 1], s.iloc[i + 1]
        d0, d1 = s.index[i - 1], s.index[i + 1]
        rec = {"cls": r.cls, "tk": r.tk, "date": r.date,
               "reaction": p1 / p0 - 1 - (spy[d1] / spy[d0] - 1)}
        for n in (5, 20, 60):
            dn = s.index[i + 1 + n]
            rec[f"drift{n}"] = s.iloc[i + 1 + n] / p1 - 1 - (spy[dn] / spy[d1] - 1)
        rows.append(rec)
    df = pd.DataFrame(rows)
    df.to_pickle("/tmp/sec_events.pkl")

    def line(d, lab):
        if len(d) < 5:
            return f"  {lab:34s} n={len(d)}"
        out = f"  {lab:34s} n={len(d):4d}  reactie {d.reaction.mean()*100:+.1f}% (med {d.reaction.median()*100:+.1f}%)"
        for n in (5, 20, 60):
            x = d[f"drift{n}"]
            t = x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))
            out += f" | d{n} {x.mean()*100:+.1f}% med {x.median()*100:+.1f}% t={t:+.1f}"
        return out

    for cls in CLASSES:
        d = df[df.cls == cls]
        print(f"\n== {cls} ==")
        print(line(d, "alle"))
        print(line(d[d.reaction <= -0.05], "eerste reactie <= -5%"))
        print(line(d[(d.reaction > -0.05) & (d.reaction < 0.05)], "reactie tussen -5% en +5%"))
        print(line(d[d.date < "2021-07-01"], "2016-2021H1"))
        print(line(d[d.date >= "2021-07-01"], "2021H2-2026"))
    print("\n== alle klassen samen, eerste reactie <= -5% ==")
    print(line(df[df.reaction <= -0.05], "alle"))


if __name__ == "__main__":
    main()
