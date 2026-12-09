"""Insiders buying their own stock (Form 4, code P): does a follower still earn after the filing?

Joris 2026-12-09 ("ja, graag testen"): copying traders/politicians/Camillo failed because the lag eats
the edge. Form 4 must be filed within 2 business days, so the lag is short.

Data: SEC "Insider Transactions Data Sets" (quarterly zips, Form 3/4/5), 2016Q1 - 2026Q3.
Event = open-market purchase (TRANS_CODE P, non-derivative, acquired) by an officer or director,
value >= $10k. Day 0 = filing date; entry at the close of the first trading day AFTER the filing
(a filing at 21:00 cannot be traded at that day's close).
  single:   every purchase filing, first per issuer per 30 days
  big_exec: CEO/CFO/President/Chair buying >= $100k
  cluster:  >= 3 distinct insiders buying the same issuer within 10 calendar days (day 0 = the
            filing that makes it 3), first per issuer per 60 days
Returns d20/d60/d120 trading days, minus SPY (and minus IWM for a small-cap check).
Caveat: yfinance has no delisted tickers, so bankrupt names drop out (upward bias).
"""
import io
import sys
import time
import zipfile

import httpx
import numpy as np
import pandas as pd

sys.path.insert(0, "/app")
from backend.sec_data import SEC_USER_AGENT  # noqa: E402

H = {"User-Agent": SEC_USER_AGENT}
BASES = ["https://www.sec.gov/files/structureddata/data/insider-transactions-data-sets/",
         "https://www.sec.gov/files/datastandardsinnovation/data/insider-transactions-data-sets/"]
CACHE = "/tmp/form4_buys.pkl"


def quarter(q: str) -> pd.DataFrame:
    for b in BASES:
        for _ in range(3):
            try:
                r = httpx.get(b + f"{q}_form345.zip", headers=H, timeout=180, follow_redirects=True)
            except Exception:
                time.sleep(3)
                continue
            if r.status_code == 200 and r.content[:2] == b"PK":
                break
            time.sleep(1)
        else:
            continue
        z = zipfile.ZipFile(io.BytesIO(r.content))
        rd = lambda n, cols: pd.read_csv(z.open(n), sep="\t", usecols=cols, dtype=str, on_bad_lines="skip")
        sub = rd("SUBMISSION.tsv", ["ACCESSION_NUMBER", "FILING_DATE", "DOCUMENT_TYPE", "ISSUERCIK", "ISSUERTRADINGSYMBOL"])
        tr = rd("NONDERIV_TRANS.tsv", ["ACCESSION_NUMBER", "TRANS_CODE", "TRANS_ACQUIRED_DISP_CD",
                                       "TRANS_SHARES", "TRANS_PRICEPERSHARE", "TRANS_DATE"])
        own = rd("REPORTINGOWNER.tsv", ["ACCESSION_NUMBER", "RPTOWNERCIK", "RPTOWNER_RELATIONSHIP", "RPTOWNER_TITLE"])
        tr = tr[(tr.TRANS_CODE == "P") & (tr.TRANS_ACQUIRED_DISP_CD == "A")].copy()
        tr["usd"] = pd.to_numeric(tr.TRANS_SHARES, errors="coerce") * pd.to_numeric(tr.TRANS_PRICEPERSHARE, errors="coerce")
        tr = tr.groupby("ACCESSION_NUMBER", as_index=False).agg(usd=("usd", "sum"), px=("TRANS_PRICEPERSHARE", "first"))
        own = own.drop_duplicates("ACCESSION_NUMBER")
        df = tr.merge(sub[sub.DOCUMENT_TYPE.isin(["4", "4/A"])], on="ACCESSION_NUMBER").merge(own, on="ACCESSION_NUMBER")
        print(q, len(df), file=sys.stderr)
        return df
    print(q, "missing", file=sys.stderr)
    return pd.DataFrame()


def load() -> pd.DataFrame:
    try:
        return pd.read_pickle(CACHE)
    except Exception:
        pass
    qs = [f"{y}q{k}" for y in range(2016, 2027) for k in range(1, 5)]
    df = pd.concat([quarter(q) for q in qs if q <= "2026q3"], ignore_index=True)
    df.to_pickle(CACHE)
    return df


def main():
    df = load()
    df["date"] = pd.to_datetime(df.FILING_DATE, format="mixed", errors="coerce")
    df["px"] = pd.to_numeric(df.px, errors="coerce")
    rel = df.RPTOWNER_RELATIONSHIP.fillna("")
    df = df[(rel.str.contains("Officer|Director", case=False)) & (df.usd >= 10_000) & (df.px >= 2)]
    df["tk"] = df.ISSUERTRADINGSYMBOL.str.upper().str.strip().str.replace(".", "-", regex=False)
    df = df[df.tk.str.fullmatch(r"[A-Z\-]{1,6}", na=False) & df.date.notna()].sort_values("date")
    title = df.RPTOWNER_TITLE.fillna("")
    df["exec"] = title.str.contains(r"CEO|Chief Executive|CFO|Chief Financial|President|Chair", case=False)
    print("purchase filings by officers/directors >= $10k:", len(df), "issuers:", df.tk.nunique(), file=sys.stderr)

    events = []
    last = {}
    for r in df.itertuples():
        if r.tk in last and (r.date - last[r.tk]).days < 30:
            continue
        last[r.tk] = r.date
        events.append(("single", r.tk, r.date, r.usd))
    last = {}
    for r in df[df.exec & (df.usd >= 100_000)].itertuples():
        if r.tk in last and (r.date - last[r.tk]).days < 30:
            continue
        last[r.tk] = r.date
        events.append(("big_exec", r.tk, r.date, r.usd))
    last = {}
    for tk, g in df.groupby("tk"):
        g = g.sort_values("date")
        for i, r in enumerate(g.itertuples()):
            win = g[(g.date <= r.date) & (g.date >= r.date - pd.Timedelta(days=10))]
            if win.RPTOWNERCIK.nunique() >= 3:
                if tk in last and (r.date - last[tk]).days < 60:
                    continue
                last[tk] = r.date
                events.append(("cluster", tk, r.date, win.usd.sum()))
    ev = pd.DataFrame(events, columns=["kind", "tk", "date", "usd"])
    print(ev.kind.value_counts().to_dict(), file=sys.stderr)

    tks = sorted(set(ev.tk))
    px = []
    for i in range(0, len(tks), 400):
        p = yf_dl(tks[i:i + 400])
        if p is not None:
            px.append(p)
    px = pd.concat(px, axis=1)
    bench = yf_dl(["SPY", "IWM"])
    rows = []
    for r in ev.itertuples():
        if r.tk not in px:
            continue
        s = px[r.tk].dropna()
        i = s.index.searchsorted(r.date, side="right")   # first close after the filing day
        if i < 1 or i >= len(s) or (s.index[i] - r.date).days > 5:
            continue
        d0 = s.index[i]
        rec = {"kind": r.kind, "tk": r.tk, "date": r.date, "usd": r.usd, "px": s.iloc[i]}
        for n in (20, 60, 120):
            if i + n < len(s):
                dn = s.index[i + n]
                raw = s.iloc[i + n] / s.iloc[i] - 1
                for b in ("SPY", "IWM"):
                    bb = bench[b]
                    rec[f"d{n}_{b}"] = raw - (bb.asof(dn) / bb.asof(d0) - 1)
        rows.append(rec)
    res = pd.DataFrame(rows)
    res.to_pickle("/tmp/form4_results.pkl")

    def line(d, lab):
        out = f"  {lab:34s} n={len(d):5d}"
        for n in (20, 60, 120):
            x = d[f"d{n}_SPY"].dropna()
            if len(x) < 10:
                continue
            # cluster by date: events on the same day are not independent
            daily = d.dropna(subset=[f"d{n}_SPY"]).groupby(d.date.dt.to_period("W"))[f"d{n}_SPY"].mean()
            t = daily.mean() / (daily.std(ddof=1) / np.sqrt(len(daily)))
            y = d[f"d{n}_IWM"].dropna()
            out += (f" | d{n} {x.mean()*100:+.1f}% med {x.median()*100:+.1f}% win {(x>0).mean()*100:.0f}% "
                    f"t(wk)={t:+.1f} vsIWM {y.mean()*100:+.1f}%")
        return out

    for k in ("single", "big_exec", "cluster"):
        d = res[res.kind == k]
        print(f"\n== {k} ==")
        print(line(d, "alle"))
        print(line(d[d.date < "2021-01-01"], "2016-2020"))
        print(line(d[d.date >= "2021-01-01"], "2021-2026"))
        print(line(d[d.px < 20], "koers < $20"))
        print(line(d[d.px >= 20], "koers >= $20"))
        print(line(d[d.usd >= 1_000_000], "aankoop >= $1M"))


def yf_dl(tks):
    import yfinance as yf
    for _ in range(3):
        try:
            p = yf.download(tks, start="2015-12-01", progress=False, auto_adjust=True, threads=True)["Close"]
            if isinstance(p, pd.Series):
                p = p.to_frame(tks[0])
            return p
        except Exception:
            time.sleep(5)
    return None


if __name__ == "__main__":
    main()
