# families -> 24h BTC-hedged event study on Binance USDT-M perps (rules in PREREG.md)
import json,re,sys,time,math,statistics as S,collections,os
from datetime import datetime
import httpx
D='/tmp/lf'; c=httpx.Client(timeout=25); FIVE=300000; H=3600000
ex=c.get('https://fapi.binance.com/fapi/v1/exchangeInfo').json()
SKIP={'BTC','ETH','USDT','USDC','FDUSD','TUSD','USDP','USDS','DAI','USD1','USDE','BUSD','AEUR','EURI'}
ev=[]
for fam,f,rx in(('B_binance_list','binance_48.json',r'^Binance Will List'),('D_binance_delist','binance_161.json',r'^Binance Will Delist')):
    for a in json.load(open(f'{D}/{f}')):
        t=a['title']
        if not re.search(rx,t): continue
        syms=re.findall(r'\(([A-Z0-9]{2,12})\)',t) if fam[0]=='B' else re.findall(r'\b[A-Z0-9]{2,12}\b',re.sub(r' on \d{4}.*','',t.split('Delist')[1]))
        ev+=[(fam,s,a['releaseDate'],str(a['id'])) for s in syms]
for a in json.load(open(f'{D}/upbit.json')):
    t=a['title']; 
    if '취소' in t: continue
    if '신규 거래지원' in t or '디지털 자산 추가' in t: fam='A_upbit_list'
    elif '거래지원 종료' in t: fam='C_upbit_delist'
    elif '유의 종목 지정 안내' in t or '유의 촉구' in t: fam='C_upbit_caution'
    else: continue
    ms=int(datetime.fromisoformat(a['first_listed_at']).timestamp()*1000)
    ev+=[(fam,s,ms,str(a['id'])) for s in re.findall(r'\(([A-Z0-9]{2,12})\)',t)]
fd=json.load(open(f'{D}/feed.json')); fd=fd if isinstance(fd,list) else next(v for v in fd.values() if isinstance(v,list))
for a in fd:
    if a['cex'] in('upbit','binance') or a['type'] not in('spot_listing','spot_delisting'): continue
    ev.append((f"x_{a['cex']}_{a['type'][5:]}",a['ticker'],a['detected_at_us']//1000,str(a['detected_at_us']//60000000)))
def kl(sym,t0,n):
    p=f'{D}/k_{sym}_{t0}_{n}.json'
    if os.path.exists(p): return json.load(open(p))
    r=c.get('https://fapi.binance.com/fapi/v1/klines',params=dict(symbol=sym,interval='5m',startTime=t0,limit=n))
    if r.status_code==429: time.sleep(60); return kl(sym,t0,n)
    k=r.json() if r.status_code==200 else []
    json.dump(k,open(p,'w')); time.sleep(.12); return k
rows=[];last={};miss=collections.Counter();tot=collections.Counter()
for fam,s,ms,nid in sorted(set(ev),key=lambda e:e[2]):
    if s in SKIP: continue
    tot[fam]+=1
    if ms-last.get((fam,s),0)<3*86400000: continue
    t0=(ms//FIVE)*FIVE; e0=-(-(ms+FIVE)//FIVE)*FIVE
    k=[];sy=None
    for pre in('','1000','1000000'):
        k=kl(pre+s+'USDT',t0-12*FIVE,900); sy=pre+s+'USDT'
        if k and k[0][0]<=t0-6*FIVE: break
        k=[]
    if not k: miss[fam]+=1; continue
    last[(fam,s)]=ms
    b={x[0]:x for x in kl('BTCUSDT',t0-12*FIVE,900)}; m={x[0]:x for x in k}
    if e0 not in m or e0 not in b: miss[fam]+=1; continue
    E=float(m[e0][1]);BE=float(b[e0][1]);pre=float(m[t0][1]) if t0 in m else E
    r=dict(fam=fam,s=s,ms=ms,nid=nid,pre=(E/pre-1)*100)
    r['vol5']=float(m[e0][7])
    for name,h in(('1',1),('4',4),('24',24),('72',72)):
        t=e0+h*H
        if t not in m or t not in b: continue
        x=float(m[t][1])/E-1;bx=float(b[t][1])/BE-1
        for side,sg in(('S',-1),('L',1)):
            st=None
            for q in range(e0,t,FIVE):
                if q in m and ((sg<0 and float(m[q][2])>=E*1.2) or (sg>0 and float(m[q][3])<=E*.8)): st=q;break
            if st: pnl=-.22-sg*(float(b[st][4])/BE-1) if st in b else -.22
            else: pnl=sg*(x-bx)
            r[side+name]=pnl*100-.25
    rows.append(r)
json.dump(rows,open(f'{D}/rows.json','w'))
def ep(rs,key):
    g=collections.defaultdict(list)
    for r in rs:
        if key in r: g[r['nid']].append((r['ms'],r[key]))
    return [S.mean(v[1] for v in x) for x in sorted(g.values(),key=lambda x:x[0][0])]
def st(v):
    if len(v)<4: return f'n={len(v)}'
    h=len(v)//2; b3=sorted(v)[:-3]
    return f'n={len(v):3d} gem {S.mean(v):+5.1f} med {S.median(v):+5.1f} win {sum(x>0 for x in v)/len(v):.0%} t={S.mean(v)/(S.stdev(v)/math.sqrt(len(v))):+.1f} helft {S.mean(v[:h]):+.1f}/{S.mean(v[h:]):+.1f} zonder top3 {S.mean(b3):+.1f} slechtste {min(v):+.0f}'
fam=collections.defaultdict(list)
for r in rows: fam[r['fam']].append(r)
fam['C_upbit_delist+caution']=fam['C_upbit_delist']+fam['C_upbit_caution']
for f in sorted(fam):
    rs=fam[f]
    if len(rs)<4: print(f,len(rs)); continue
    print(f'\n## {f} munten={len(rs)} zonder perp={miss[f]} van {tot[f]}; {datetime.utcfromtimestamp(rs[0]["ms"]/1000):%Y-%m}.. pre-move {S.mean(r["pre"] for r in rs):+.1f}% mediaan 5m-volume ${S.median(r["vol5"] for r in rs):,.0f}')
    for k in('S24','S1','S4','S72','L1','L24'): print('  ',k.ljust(4),st(ep(rs,k)))
