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
        past=[t for t in s.t if t<=t0]
        g=collections.defaultdict(list)
        for t in past:g[how(t)].append(min(s.r[t],.0025))
        m={h:S.mean(v) for h,v in g.items()};av=S.mean(m.values());rec=[t for t in past if t>t0-look*86400000]
        lvl=sum(s.r[t] for t in rec)/sum(m.get(how(t),av) for t in rec)
        return lvl*sum(m.get(how(t),av) for t in range(t0+H,END+1,H))
V={p:Vol(p) for p in px}
print('\nNU: markt target spot | bid/ask JA | kans bij vol 14d / 45d')
for x in sorted(T,key=lambda x:(x['p'],x['K'])):
    L=x['book'];s0=px[x['p']][max(px[x['p']])];t0=max(px[x['p']])
    a,b=(touch(s0,x['K'],V[x['p']].rem(t0,l)) for l in(14,45));f=lambda l:float(l[0]['px']) if l else None
    print(f"{x['p']:10s} {x['K']:>8g} {s0:>9.2f} | {f(L[0])} / {f(L[1])} | {a:.3f} / {b:.3f} | diepte ${float(L[0][0]['px'])*float(L[0][0]['sz']):.0f}")
print('\nHISTORIE: gemiddelde (markt-model) in centen, uur met handel, per kansbak; model 14d en 45d')
rows=[]
for x in T:
    for t,c,v in x['c'][::6]:
        if v<=0 or t not in px[x['p']] or END-t<12*H:continue
        s0=px[x['p']][t];q=[touch(s0,x['K'],V[x['p']].rem(t,l)) for l in(14,45)]
        rows.append((x['p'],x['K'],t,c,q[0],q[1]))
json.dump(rows,open('rows.json','w'));print('punten',len(rows))
for lo,hi in((0,.05),(.05,.15),(.15,.35),(.35,.65),(.65,1.01)):
    r=[z for z in rows if lo<=(z[4]+z[5])/2<hi]
    if r:
        bm=collections.defaultdict(list)
        for z in r:bm[(z[0],z[1])].append((z[3]-(z[4]+z[5])/2)*100)
        m=[S.mean(v) for v in bm.values()];print(f'model {lo}-{hi}: n={len(r)} markten={len(bm)} JA-prijs {S.mean(z[3] for z in r):.3f} model {S.mean((z[4]+z[5])/2 for z in r):.3f}; per markt gem {S.mean(m):+.1f}c, te duur in {sum(y>0 for y in m)}/{len(m)}')
for p in px:
    r=[z for z in rows if z[0]==p];print(p,len(r),'markt-model14 %+.1fc  markt-model45 %+.1fc'%tuple(100*S.mean(z[3]-z[i] for z in r) for i in(4,5)))
# Deribit
def db(c):return json.load(U.urlopen(f'https://www.deribit.com/api/v2/public/get_book_summary_by_currency?currency={c}&kind=option',timeout=20))['result']
R=[r for r in db('BTC') if r.get('mark_iv')];s0=float(hl({'type':'allMids'})['BTC'])
def iv(exp,K):
    c={float(r['instrument_name'].split('-')[2]):r['mark_iv']/100 for r in R if r['instrument_name'].split('-')[1]==exp and (r['instrument_name'][-1]=='C')==(float(r['instrument_name'].split('-')[2])>=s0)}
    ks=sorted(c);K=min(max(K,ks[0]),ks[-1]);j=next(i for i,k in enumerate(ks) if k>=K)
    if ks[j]==K or j==0:return c[ks[j]],ks[0],ks[-1]
    w=(K-ks[j-1])/(ks[j]-ks[j-1]);return c[ks[j-1]]*(1-w)+c[ks[j]]*w,ks[0],ks[-1]
print('\nDERIBIT vs touch BTC, spot',s0)
for x in T:
    if x['p']=='BTC':
        v,lo,hi=iv('1JAN27',x['K']);Y=(END-now)/3.156e10;b=[float(l[0]['px']) for l in x['book']];print(x['K'],'HL',b,'Deribit-touch %.3f iv %.0f%% strikes %g-%g'%(touch(s0,x['K'],v*v*Y),v*100,lo,hi))
print('\nDagelijkse BTC-binaries vs Deribit (digital uit call-spread via iv)')
o=hl({'type':'outcomeMeta'});MON=('JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC')
for x in o['outcomes']:
    if x['name']!='template:binaryPrice' or 'perp:BTC|' not in x['description']:continue
    d=dict(p.split(':',1) for p in x['description'].split('|'));e=datetime.strptime(d['time'],'%Y%m%d-%H%M').replace(tzinfo=timezone.utc);K=float(d['threshold']);left=e.timestamp()-time.time()
    if left<4*3600:continue
    b=hl({'type':'l2Book','coin':f"#{x['outcome']}0"});time.sleep(.2)
    if not b or not b['levels'][0] or not b['levels'][1]:continue
    B,A=(float(l[0]['px']) for l in b['levels'])
    if A-B>.08:continue
    ex=[e2 for e2 in (f"{q.day}{MON[q.month-1]}{q.year%100}" for q in (datetime.fromtimestamp(e.timestamp()+i*86400,timezone.utc) for i in range(0,4))) if any(f'-{e2}-' in r['instrument_name'] for r in R)]
    if not ex:continue
    Y=left/3.156e7;v,_,_=iv(ex[0],K);v2,_,_=iv(ex[0],K*1.01);v1,_,_=iv(ex[0],K*.99)
    dd=lambda K,v:(math.log(s0/K)-v*v*Y/2)/(v*Y**.5);C=lambda K,v:s0*N(dd(K,v)+v*Y**.5)-K*N(dd(K,v))
    p=(C(K*.99,v1)-C(K*1.01,v2))/(K*.02);print(x.get('venue'),d['time'],K,f'HL {B:.3f}/{A:.3f} Deribit {p:.3f}  verschil mid {100*((A+B)/2-p):+.1f}c  $ {B*float(b["levels"][0][0]["sz"]):.0f}/{A*float(b["levels"][1][0]["sz"]):.0f}')
