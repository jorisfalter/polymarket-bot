# Resting deep quotes on io/para at fair*(1 -+ k), hedge on xyz twin. All prices from trades. $500 per fill, max 1 open per side/market.
import gzip,json,glob,collections
import numpy as np
from bisect import bisect_right as br
T=collections.defaultdict(list)
for f in sorted(glob.glob('/data_tape/*.gz')):
    try:
        for l in gzip.open(f,'rt'):
            try:r=json.loads(l)
            except:continue
            T[r['c']].append((r['t'],float(r['px']),1 if r['s']=='B' else -1,float(r['px'])*float(r['sz'])))
    except EOFError:pass
for v in T.values(): v.sort(key=lambda z:z[0])
MK,TK=0.3,0.9   # our base-tier growth-mode fees in bps, checked separately
class Q:
    def __init__(s,v):
        s.tb=[z[0] for z in v if z[2]>0];s.pb=[z[1] for z in v if z[2]>0];s.ts=[z[0] for z in v if z[2]<0];s.ps=[z[1] for z in v if z[2]<0]
    def at(s,t,age):   # (bid proxy, ask proxy) as of t
        i=br(s.tb,t)-1;j=br(s.ts,t)-1
        if i<0 or j<0 or t-s.tb[i]>age or t-s.ts[j]>age:return None
        a,b=s.ps[j],s.pb[i]; return (min(a,b),max(a,b))
def sim(c,k,lat=2000,hold=600000,cap=500):
    a=T[c];x=Q(T['xyz:'+c.split(':')[1]]);y=Q(a);busy={1:0,-1:0};out=[];hist=[];last=0
    for t,p,s,n in a:
        f=x.at(t-lat,60000)     # our quote is based on info lat ms old
        if not f: continue
        m=(f[0]+f[1])/2
        h=[g for u,g in hist[-300:] if t-u<6*3600000]
        if len(h)>=20 and t>=busy[s]:
            base=float(np.median(h)); q=m*(1+(base+s*k)/1e4)   # sell quote above if taker buys (s=1)
            if (p-q)*s>0:        # traded strictly through our level
                hd=x.at(t+lat,120000); e2=t+hold; ex=y.at(e2,3600000); hx=x.at(e2,600000)
                if hd and ex and hx:
                    # we sold io (s=1): buy xyz at ask; exit: buy io at ask, sell xyz at bid
                    if s>0: g=(q/ex[1]-1)+(hx[0]/hd[1]-1)
                    else: g=(ex[0]/q-1)+(hd[0]/hx[1]-1)
                    usd=min(cap,n); out.append((t,(g*1e4-MK-3*TK)*usd/1e4,g*1e4-MK-3*TK,usd)); busy[s]=t+hold
        if t-last>5000: hist.append((t,(p/m-1)*1e4));last=t
    return out
pairs=[c for c in T if not c.startswith('xyz:') and 'xyz:'+c.split(':')[1] in T and len(T[c])>800]
ndays=8
for k in(5,10,20,40):
    tot=[];per=[]
    for c in pairs:
        o=sim(c,k); tot+=o
        if o: per.append((round(sum(z[1] for z in o)/ndays,2),c,len(o),round(float(np.mean([z[2] for z in o])),1)))
    d=collections.defaultdict(float)
    for z in tot:d[z[0]//86400000]+=z[1]
    v=np.array([z[2] for z in tot]); srt=sorted(z[1] for z in tot)
    print(f'k={k}bps fills/dag {len(tot)/ndays:.0f} netto gem {v.mean():+.1f} med {np.median(v):+.1f} bps win {np.mean(v>0):.0%} t={v.mean()/v.std()*len(v)**.5:+.1f} ${sum(srt)/ndays:.2f}/dag; zonder beste 10: ${sum(srt[:-10])/ndays:.2f}; gem inzet ${np.mean([z[3] for z in tot]):.0f}; dagen {[round(x,1) for _,x in sorted(d.items())]}')
    print('   ',sorted(per,reverse=True)[:7],'...',sorted(per)[:3],flush=True)
for h in(3600000,):
    tot=[z for c in pairs for z in sim(c,20,hold=h)];v=np.array([z[2] for z in tot]);print('k=20 hold 1u',len(tot),v.mean().round(1),np.median(v).round(1),round(sum(z[1] for z in tot)/ndays,2))
tot=[z for c in pairs for z in sim(c,20,lat=10000)];v=np.array([z[2] for z in tot]);print('k=20 10s trager',len(tot),v.mean().round(1),np.median(v).round(1),round(sum(z[1] for z in tot)/ndays,2))
