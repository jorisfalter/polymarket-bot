import httpx,re,json,os,time,math,warnings; warnings.filterwarnings('ignore')
import numpy as np,pandas as pd,yfinance as yf
from concurrent.futures import ThreadPoolExecutor
D='/tmp/lf'; c=httpx.Client(timeout=30)
syms=[];mk=''
while True:
    t=c.get('https://s3-ap-northeast-1.amazonaws.com/data.binance.vision',params={'delimiter':'/','prefix':'data/futures/um/monthly/klines/','marker':mk}).text
    p=re.findall(r'<Prefix>data/futures/um/monthly/klines/([^/<]+)/</Prefix>',t); syms+=p
    if '<IsTruncated>true' not in t or not p: break
    mk=f'data/futures/um/monthly/klines/{p[-1]}/'
syms=sorted({s for s in syms if s.endswith('USDT') and s.isascii()}); 
info={x['symbol']:x for x in c.get('https://fapi.binance.com/fapi/v1/exchangeInfo').json()['symbols']}
syms=[s for s in syms if info.get(s,{}).get('underlyingType','COIN')=='COIN' and s not in('USDCUSDT','BTCDOMUSDT','DEFIUSDT','BTCSTUSDT')]
print('symbolen',len(syms),'waarvan niet meer verhandeld',sum(info.get(s,{}).get('status')!='TRADING' for s in syms),flush=True)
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
    with ThreadPoolExecutor(3) as e: dd=dict(e.map(day,syms))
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
vol=R.rolling(30).std()
x={}
x['X1 crypto momentum 28d']=run(P.pct_change(28,fill_method=None),7)
x['X2 crypto reversal 1d']=run(-R,1)
x['X3 funding carry']=run(-F.rolling(7).sum(),7)
x['X4 crypto trend 28d']=run(P.pct_change(28,fill_method=None),7,wfun=lambda s,d:(lambda w:w/w.abs().sum())(np.sign(s)/vol.loc[d,s.index].clip(lower=.01)))
cc=(F['BTCUSDT']+F['ETHUSDT'])/2/2   # half capital per leg
x['X5 cash-and-carry BTC/ETH']=cc
for n,r in x.items(): rep(n,r)
for y in range(2021,2027): print(y,{n[:2]:round(r[r.index.year==y].sum()*100,1) for n,r in x.items()})
pd.DataFrame(x).to_pickle(f'{D}/x.pkl')
A=['SPY','EFA','EEM','TLT','IEF','GLD','DBC','VNQ'];B=['XLB','XLE','XLF','XLI','XLK','XLP','XLU','XLV','XLY']
q=yf.download(A+B,start='2004-01-01',auto_adjust=True,progress=False); C=q['Close'];O=q['Open'];M=C.resample('M').last().iloc[:-1];mr=M.pct_change(fill_method=None)
w=(M[A]>M[A].rolling(10).mean()).astype(float)/8; r=(w.shift(1)*mr[A]).sum(axis=1)-w.diff().abs().sum(axis=1).shift(1)*.0005
s0='2007-01'; rep('E1 trend 8 ETFs',r[s0:],12); rep('   gewoon vasthouden',mr[A].mean(axis=1)[s0:],12)
m=M[B].shift(1)/M[B].shift(12)-1; w=(m.rank(axis=1,ascending=False)<=3)/3.; r=(w.shift(1)*mr[B]).sum(axis=1)-w.diff().abs().sum(axis=1).shift(1)*.0005
rep('E2 sectormomentum top3',r[s0:],12); rep('   SPY',mr['SPY'][s0:],12); rep('   E2 min SPY',(r-mr['SPY'])[s0:],12)
on=O['SPY']/C['SPY'].shift(1)-1; rep('E3 SPY overnacht bruto',on[s0:],252); rep('E3 SPY overnacht na kosten',on[s0:]-.001,252)
d=C['SPY'].pct_change(); g=d.groupby([d.index.year,d.index.month]); f=g.cumcount(); l=g.cumcount(ascending=False); tm=(f<3)|(l==0)
rep('E4 maandwissel SPY (kosten)',(d.where(tm,0)-.001/4*tm)[s0:],252); print('   per dag: wissel %.3f%% andere %.3f%%'%(d[s0:][tm[s0:]].mean()*100,d[s0:][~tm[s0:]].mean()*100))
