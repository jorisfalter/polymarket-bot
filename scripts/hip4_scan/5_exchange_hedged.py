import json,urllib.request as U,time,math,collections,statistics as S
from datetime import datetime,timezone
def hl(b,n=4):
    for i in range(n):
        try:return json.load(U.urlopen(U.Request('https://api.hyperliquid.xyz/info',json.dumps(b).encode(),{'Content-Type':'application/json'}),timeout=25))
        except Exception:time.sleep(4)
N=lambda x:.5*(1+math.erf(x/2**.5));H=3600000;now=int(time.time()*1000)
def touch(S0,K,var):   # P(max/min hits K), driftless price (-s2/2 log drift)
    if var<=0:return 0.
    s=var**.5;b=abs(math.log(K/S0));mu=-var/2 if K>S0 else var/2
    return min(1.,N((-b+mu)/s)+math.exp(2*mu*b/var)*N((-b-mu)/s))
T=json.load(open('touch.json'));END=int(datetime(2027,1,1,tzinfo=timezone.utc).timestamp()*1000)
px={}
for x in T:
    d=dict(p.split(':',1) for p in x['description'].split('|'));x['p'],x['K']=d['perp'],float(d['target'])
for p in {x['p'] for x in T}:
    k=hl({'type':'candleSnapshot','req':{'coin':p,'interval':'1h','startTime':now-200*86400000,'endTime':now}});px[p]={q['t']:float(q['c']) for q in k};time.sleep(1)
    print(p,len(k),'nu',k[-1]['c'])
how=lambda t:(t//H)%168
class Vol:
    def __init__(s,p):
        t=sorted(px[p]);s.r={b:math.log(px[p][b]/px[p][a])**2 for a,b in zip(t,t[1:]) if b-a==H};s.t=sorted(s.r)
    def rem(s,t0,look):   # expected variance t0..END: hour-of-week shape (no look-ahead) x level of last `look` days
        if not hasattr(s,'c'):s.c={}
        dk=(t0//86400000,look)      # shape and level as of the start of that day: no look-ahead
        if dk not in s.c:
            d0=dk[0]*86400000;past=[t for t in s.t if t<=d0]
            g=collections.defaultdict(list)
            for t in past:g[how(t)].append(min(s.r[t],.0025))
            m={h:S.mean(v) for h,v in g.items()};av=S.mean(m.values());rec=[t for t in past if t>d0-look*86400000]
            s.c[dk]=(m,av,sum(s.r[t] for t in rec)/sum(m.get(how(t),av) for t in rec))
        m,av,lvl=s.c[dk]
        return lvl*sum(m.get(how(t),av) for t in range(t0+H,END+1,H))
V={p:Vol(p) for p in px}

O=json.load(open('iv.json'))
def bsiv(p,s,k,Y,call):
    lo,hi=.01,3
    for _ in range(60):
        v=(lo+hi)/2;d=(math.log(s/k)+v*v*Y/2)/(v*Y**.5);c=s*N(d)-k*N(d-v*Y**.5);c=c if call else c-s+k
        lo,hi=(v,hi) if c<p else (lo,v)
    return v
print('\nBEURSOPTIES vs HL-touch (variantie tot 31/12-slot uit optie-iv op dezelfde afstand)')
for t,p in(('SPY','xyz:SP500'),('GLD','xyz:GOLD'),('USO','xyz:CL')):
    for e,z in O.get(t,{}).items():
        # last quotes are from the 24/12 close; total variance from then to expiry
        Y=(datetime.fromisoformat(e+'T21:00+00:00')-datetime(2026,12,24,18,tzinfo=timezone.utc)).total_seconds()/3.156e7
        for x in sorted((x for x in T if x['p']==p),key=lambda x:x['K']):
            s0=px[p][max(px[p])];m=x['K']/s0-1;q=[y for y in z['q'] if y[0]*m>0]
            if not q:continue
            y=min(q,key=lambda y:abs(y[0]-m))
            if abs(y[0]-m)>.006:continue
            v=bsiv(y[1],z['s'],y[2],Y,m>0);L=x['book'];print(t,e,x['K'],'HL',L[0][0]['px'],L[1][0]['px'],'beurs %.3f (iv %.0f%%)'%(touch(s0,x['K'],v*v*Y),v*100))
print('\nAFGEDEKT JA KOPEN: instap op slotkoers per markt, elke 6u nieuwe instap, delta-hedge per uur, waardering nu op bid')
res=[]
for x in T:
    P=px[x['p']];C={t:c for t,c,v in x['c'] if v>0};ts=sorted(P);vol=V[x['p']];last=max(P);fee=.00009 if x['p'][0]=='x' else .00045
    if not x['book'][0]:continue
    bid=float(x['book'][0][0]['px']);cache={}
    def delta(t):
        if t not in cache:
            va=(vol.rem(t,14)+vol.rem(t,45))/2;s=P[t];cache[t]=(touch(s*1.001,x['K'],va)-touch(s*.999,x['K'],va))/(.002*s)
        return cache[t]
    R2=[]
    for t0 in sorted(C)[::24]:
        if last-t0<48*H or not .03<C[t0]<.9:continue
        pnl=bid-C[t0]-.01;h=0;seq=[t for t in ts if t>=t0][::3]
        for a,b in zip(seq,seq[1:]):
            d=-delta(a);pnl-=abs(d-h)*P[a]*fee;h=d;pnl+=h*(P[b]-P[a])
        R2.append((pnl*100,C[t0]))
    if R2:res.append((x['p'],x['K'],len(R2),S.mean(r[0] for r in R2),S.mean(r[1] for r in R2),R2[0][0]))
for r in sorted(res):print('%s %g n=%d gem %+.1fc (instap %.2f) eerste %+.1fc'%r)
print('per markt gem %+.1fc, positief %d/%d'%(S.mean(r[3] for r in res),sum(r[3]>0 for r in res),len(res)))
for p in px:
    q=[r[3] for r in res if r[0]==p]
    if q:print(p,round(S.mean(q),1),len(q))
