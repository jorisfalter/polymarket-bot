import httpx,re,json,os,time,math,warnings; warnings.filterwarnings('ignore')
import numpy as np,pandas as pd,yfinance as yf
from concurrent.futures import ThreadPoolExecutor
D='/tmp/lf'; c=httpx.Client(timeout=30)
S0=1609459200000
def call(path,p):
    for i in range(5):
        r=c.get('https://fapi.binance.com'+path,params=p)
        if r.status_code==200:
            w=int(r.headers.get('x-mbx-used-weight-1m',0) or 0)
            if w>1500: time.sleep(20)
            return r.json()
        if r.status_code in(418,429): time.sleep(65)
        else: return []
    return []
def day(s):
    o=[];t=S0
    while True:
        k=call('/fapi/v1/klines',dict(symbol=s,interval='1d',startTime=t,limit=1000)); o+=k
        if len(k)<1000: break
        t=k[-1][0]+1
    return s,[(x[0],float(x[4]),float(x[7])) for x in o]
f=f'{D}/daily.json'
if os.path.exists(f): dd=json.load(open(f))
else:
    with ThreadPoolExecutor(3) as e: raise SystemExit
    json.dump(dd,open(f,'w'))
ix=lambda s,j:pd.Series({pd.Timestamp(x[0],unit='ms'):x[j] for x in dd[s]},dtype=float)
P=pd.DataFrame({s:ix(s,1) for s in dd if len(dd[s])>40}).sort_index(); V=pd.DataFrame({s:ix(s,2) for s in P}).reindex(P.index)
P=P.iloc[:-1];V=V.iloc[:-1]; R=P.pct_change(fill_method=None).clip(upper=5)
rk=V.rolling(30).mean().where(P.rolling(35).count()>=35).rank(axis=1,ascending=False); U=(rk<=50)
need=[s for s in P if U[s].any()]; print('ooit top50',len(need),flush=True)
def fun(s):
    o=[];t=S0
    while True:
        k=call('/fapi/v1/fundingRate',dict(symbol=s,startTime=t,limit=1000)); o+=k
        if len(k)<1000: break
        t=k[-1]['fundingTime']+1
        time.sleep(.6)
    return s,[(x['fundingTime'],float(x['fundingRate'])) for x in o]
f=f'{D}/fund.json'
if os.path.exists(f): fu=json.load(open(f))
else:
    with ThreadPoolExecutor(1) as e: fu=dict(e.map(fun,need))
    json.dump(fu,open(f,'w'))
F=pd.DataFrame({s:pd.Series([y for _,y in v],index=pd.to_datetime([x for x,_ in v],unit='ms')).resample('1D').sum() for s,v in fu.items() if v}).reindex(index=P.index,columns=P.columns).fillna(0)
def rep(n,r,py=365,cmp=None):
    r=r.dropna(); r=r[r.ne(0).cumsum()>0]; h=len(r)//2; sh=lambda x:x.mean()/x.std()*math.sqrt(py); q=(1+r).cumprod()
    print(f'{n:30s} {r.index[0]:%Y-%m} jaar {r.mean()*py*100:+6.1f}% vol {r.std()*math.sqrt(py)*100:4.0f}% Sharpe {sh(r):+.2f} t={r.mean()/r.std()*math.sqrt(len(r)):+.1f} maxDD {((q/q.cummax())-1).min()*100:.0f}% helft {sh(r[:h]):+.2f}/{sh(r[h:]):+.2f} laatste2j {sh(r[-2*py:]):+.2f} ({r[-2*py:].mean()*py*100:+.0f}%/j)',flush=True)
def run(sig,every,ls=True,wfun=None):
    W=pd.DataFrame(np.nan,index=P.index,columns=P.columns)
    for i in range(60,len(P),every):
        d=P.index[i]; x=sig.loc[d].where(U.loc[d]).dropna()
        if len(x)<20: continue
        w=pd.Series(0.,P.columns)
        if wfun is None:
            n=len(x)//5; o=x.sort_values(); w[o.index[-n:]]=.5/n; w[o.index[:n]]=-.5/n
        else: w=wfun(x,d).reindex(P.columns).fillna(0)
        W.loc[d]=w
    W=W.ffill().fillna(0); pos=W.shift(1).fillna(0)
    return (pos*(R.fillna(0)-F)).sum(axis=1)-W.diff().abs().sum(axis=1).shift(1).fillna(0)*.001

hl={u['name'].replace('kPEPE','1000PEPE') for u in c.post('https://api.hyperliquid.xyz/info',json={'type':'meta'}).json()['universe'] if not u.get('isDelisted')}
VR=V.rolling(30).mean().where(P.rolling(35).count()>=35)
def book(top=50,cost=.001,off=60,every=7,lag=1,look=7,cols=None,frac=5,legs=None,wk=None):
    sig=-F.rolling(look).sum(); vr=VR if cols is None else VR[cols]; W={}
    rk=vr.rank(axis=1,ascending=False)<=top
    for i in range(off,len(P),every):
        d=P.index[i]; x=sig.loc[d].reindex(vr.columns)[rk.loc[d]].dropna()
        if len(x)<15: continue
        n=legs or len(x)//frac; o=x.sort_values(kind='stable'); w=pd.Series(0.,P.columns); w[o.index[-n:]]=.5/n; w[o.index[:n]]=-.5/n; W[d]=w
    W=pd.DataFrame(W).T.reindex(P.index).ffill().fillna(0); pos=W.shift(lag).fillna(0)
    tc=W.diff().abs().sum(axis=1).shift(lag).fillna(0)*cost
    return pos,tc
def net(**k): p,t=book(**k); return (p*(R.fillna(0)-F)).sum(axis=1)-t

un=c.post('https://api.hyperliquid.xyz/info',json={'type':'meta'}).json()['universe']; print('HL totaal',len(un),'verwijderd',sum(bool(u.get('isDelisted')) for u in un))
start={}
fn=f'{D}/hlstart.json'
if os.path.exists(fn): start=json.load(open(fn))
else:
    for u in un:
        n=u['name']; b=('1000'+n[1:] if n[0]=='k' else n)+'USDT'
        if b not in P: b='1000'+b
        if b not in P: continue
        for a in range(5):
            r=c.post('https://api.hyperliquid.xyz/info',json={'type':'candleSnapshot','req':{'coin':n,'interval':'1d','startTime':S0,'endTime':int(time.time()*1000)}})
            if r.status_code==200: break
            time.sleep(20)
        k=r.json() if r.status_code==200 else []
        k=[x for x in k if float(x['v'])>0]
        if k: start[b]=[k[0]['t'],k[-1]['t']]
        time.sleep(.6)
    json.dump(start,open(fn,'w'))
print('gekoppeld',len(start))
M=pd.DataFrame(False,P.index,P.columns)
for b,(x,y) in start.items(): M.loc[pd.Timestamp(x,unit='ms'):pd.Timestamp(y,unit='ms'),b]=True
VR=VR.where(M); 
def tr(**k): return sum(net(off=60+o,**k) for o in range(7))/7
g=tr(); rep('HL punt-in-tijd, 7 dagen',g); print({y:round(g[g.index.year==y].sum()*100,1) for y in range(2023,2027)})
for o in range(7): rep(f'  weekdag +{o}',net(off=60+o))
rep('kosten 0,20%',tr(cost=.002)); rep('5+5, 0,20%',tr(legs=5,cost=.002)); rep('funding 3d',tr(look=3)); rep('funding 14d',tr(look=14)); rep('top30',tr(top=30)); rep('top100',tr(top=100))
z=[book(off=60+o) for o in range(7)]; p=sum(x[0] for x in z)/7; print('prijs %+.1f funding %+.1f kosten -%.1f per jaar'%((p*R.fillna(0)).sum(axis=1)[g.ne(0)].mean()*36500,-(p*F).sum(axis=1)[g.ne(0)].mean()*36500,(sum(x[1] for x in z)/7)[g.ne(0)].mean()*36500))
