import math,warnings;warnings.filterwarnings('ignore')
import numpy as np,pandas as pd,yfinance as yf
def rep(n,r,py=365,cmp=None):
    r=r.dropna(); r=r[r.ne(0).cumsum()>0]; h=len(r)//2; sh=lambda x:x.mean()/x.std()*math.sqrt(py); q=(1+r).cumprod()
    print(f'{n:30s} {r.index[0]:%Y-%m} jaar {r.mean()*py*100:+6.1f}% vol {r.std()*math.sqrt(py)*100:4.0f}% Sharpe {sh(r):+.2f} t={r.mean()/r.std()*math.sqrt(len(r)):+.1f} maxDD {((q/q.cummax())-1).min()*100:.0f}% helft {sh(r[:h]):+.2f}/{sh(r[h:]):+.2f} laatste2j {sh(r[-2*py:]):+.2f} ({r[-2*py:].mean()*py*100:+.0f}%/j)',flush=True)
A=['SPY','EFA','EEM','TLT','IEF','GLD','DBC','VNQ'];B=['XLB','XLE','XLF','XLI','XLK','XLP','XLU','XLV','XLY']
q=yf.download(A+B,start='2004-01-01',auto_adjust=True,progress=False); C=q['Close'];O=q['Open'];M=C.resample('M').last().iloc[:-1];mr=M.pct_change(fill_method=None)
w=(M[A]>M[A].rolling(10).mean()).astype(float)/8; r=(w.shift(1)*mr[A]).sum(axis=1)-w.diff().abs().sum(axis=1).shift(1)*.0005
s0='2007-01'; rep('E1 trend 8 ETFs',r[s0:],12); rep('   gewoon vasthouden',mr[A].mean(axis=1)[s0:],12)
m=M[B].shift(1)/M[B].shift(12)-1; w=(m.rank(axis=1,ascending=False)<=3)/3.; r=(w.shift(1)*mr[B]).sum(axis=1)-w.diff().abs().sum(axis=1).shift(1)*.0005
rep('E2 sectormomentum top3',r[s0:],12); rep('   SPY',mr['SPY'][s0:],12); rep('   E2 min SPY',(r-mr['SPY'])[s0:],12)
on=O['SPY']/C['SPY'].shift(1)-1; rep('E3 SPY overnacht bruto',on[s0:],252); rep('E3 SPY overnacht na kosten',on[s0:]-.001,252)
d=C['SPY'].pct_change(); g=d.groupby([d.index.year,d.index.month]); f=g.cumcount(); l=g.cumcount(ascending=False); tm=(f<3)|(l==0)
rep('E4 maandwissel SPY (kosten)',(d.where(tm,0)-.001/4*tm)[s0:],252); print('   per dag: wissel %.3f%% andere %.3f%%'%(d[s0:][tm[s0:]].mean()*100,d[s0:][~tm[s0:]].mean()*100))
