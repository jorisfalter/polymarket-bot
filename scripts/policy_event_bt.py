import yfinance as yf, pandas as pd, numpy as np
EQ=["AMAT","LRCX","KLAC","ASML"]
# (label, T = first trading day the market could react, tickers, benchmark, direction, kind)
EV=[
("Huawei entity list",        "2019-05-16",EQ,"QQQ",-1,"export"),
("Huawei FDPR",               "2020-05-15",EQ,"QQQ",-1,"export"),
("SMIC entity list",          "2020-12-18",EQ,"QQQ",-1,"export"),
("NVDA A100 curbs (8-K)",     "2022-09-01",["NVDA","AMD"],"QQQ",-1,"export"),
("BIS Oct-7 rules",           "2022-10-10",EQ+["NVDA"],"QQQ",-1,"export"),
("NL/JP join controls",       "2023-01-30",EQ,"QQQ",-1,"export"),
("Dutch DUV rules",           "2023-06-30",EQ,"QQQ",-1,"export"),
("BIS Oct-17 update",         "2023-10-17",EQ+["NVDA"],"QQQ",-1,"export"),
("Bloomberg tougher curbs",   "2024-07-17",EQ,"QQQ",-1,"export"),
("BIS Dec-2 rules",           "2024-12-02",EQ,"QQQ",-1,"export"),
("AI diffusion rule",         "2025-01-13",["NVDA","AMD"],"QQQ",-1,"export"),
("H20 license (8-K)",         "2025-04-16",["NVDA","AMD"],"QQQ",-1,"export"),
("CN gallium/germanium",      "2023-07-05",["MP","REMX"],"SPY",1,"china_retal"),
("CN Ga/Ge ban to US",        "2024-12-03",["MP","REMX"],"SPY",1,"china_retal"),
("CN rare earth controls",    "2025-04-04",["MP","REMX"],"SPY",1,"china_retal"),
("CN broad RE controls",      "2025-10-09",["MP","REMX"],"SPY",1,"china_retal"),
("Biosecure Senate cttee",    "2024-03-07",["2359.HK","2269.HK"],"^HSI",-1,"law"),
("Biosecure House vote",      "2024-09-10",["2359.HK","2269.HK"],"^HSI",-1,"law"),
("IRA Manchin deal",          "2022-07-28",["ENPH","FSLR","RUN"],"SPY",1,"law"),
("IRA Senate vote",           "2022-08-08",["ENPH","FSLR","RUN"],"SPY",1,"law"),
("GENIUS Senate vote",        "2025-06-18",["COIN","CRCL"],"SPY",1,"law"),
("GENIUS House vote",         "2025-07-18",["COIN","CRCL"],"SPY",1,"law"),
("OBBBA Senate solar draft",  "2025-06-17",["ENPH","RUN","SEDG"],"SPY",-1,"law"),
]
tk=sorted({t for e in EV for t in e[2]}|{e[3] for e in EV})
px=yf.download(tk,start="2019-01-01",end="2026-12-24",auto_adjust=True,progress=False)["Close"]
rows=[]
for lab,T,tks,bm,dr,kind in EV:
    s=px[tks+[bm]].dropna(how="all")
    i=s.index.searchsorted(pd.Timestamp(T))
    def ret(a,b):
        r=(s.iloc[i+b]/s.iloc[i+a]-1)
        return dr*(r[tks].mean()-r[bm])*100
    rows.append(dict(ev=lab,T=str(s.index[i].date()),kind=kind,pre5=ret(-6,-1),r0=ret(-1,0),c1=ret(0,1),c5=ret(0,5),c10=ret(0,10)))
df=pd.DataFrame(rows).round(1)
print(df.to_string(index=False))
for k,g in [("ALL",df)]+list(df.groupby("kind")):
    print(k,"n",len(g)," ".join(f"{c} {g[c].mean():+.1f} (t {g[c].mean()/g[c].std()*len(g)**.5:.1f}, {int((g[c]>0).mean()*100)}%+)" for c in ["pre5","r0","c1","c5","c10"]))
