import json,urllib.request as U,time,math,statistics as S,collections
def hl(b):
    for i in range(6):
        try:return json.load(U.urlopen(U.Request('https://api.hyperliquid.xyz/info',json.dumps(b).encode(),{'Content-Type':'application/json'}),timeout=20))
        except Exception: time.sleep(12)
def get(u):
    for i in range(3):
        try:return json.load(U.urlopen(U.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=25))
        except Exception: time.sleep(5)
print('== orderboek nu: spread bps, diepte op beste prijs')
for c in('xyz:WULF','xyz:KRE','xyz:SMCI','xyz:STX','xyz:COHR','xyz:IBIDEN','xyz:U','io:GOOGL','io:MSFT','io:TCNT','io:NVDL','mkts:BVIV','para:HYPE2','para:TOTAL2','xyz:OPENAI','xyz:NVDA'):
    b=hl({'type':'l2Book','coin':c})['levels']
    if b[0] and b[1]:
        x,y=float(b[0][0]['px']),float(b[1][0]['px']);print(f"{c:12s} {(y/x-1)*1e4:6.1f} bps  ${x*float(b[0][0]['sz']):,.0f} / ${y*float(b[1][0]['sz']):,.0f}")
    time.sleep(.3)
tr={s['symbol'] for s in get('https://fapi.binance.com/fapi/v1/exchangeInfo')['symbols'] if s['status']=='TRADING'}
R=[r for r in json.load(open('hl.json')) if r['dex']=='main' and r['b']+'USDT' in tr and r['vol']>7e5];R.sort(key=lambda r:-r['vol']);R=R[:48]
now=int(time.time()*1000);H=3600000;F={}
for r in R:
    c=r['b'];h=[];t=now-60*86400000
    while t<now-H:
        k=hl({'type':'fundingHistory','coin':c,'startTime':t}) or []
        h+=k;time.sleep(3)
        if len(k)<400:break
        t=k[-1]['time']+1
    b=get(f'https://fapi.binance.com/fapi/v1/fundingRate?symbol={c}USDT&startTime={now-60*86400000}&limit=1000') or []
    p=get(f'https://fapi.binance.com/fapi/v1/klines?symbol={c}USDT&interval=1d&limit=2')
    d=collections.defaultdict(lambda:[0,0])
    for x in h:d[(x['time']-1000)//86400000][0]+=float(x['fundingRate'])*100
    for x in b:d[(x['fundingTime']-1000)//86400000][1]+=float(x['fundingRate'])*100
    F[c]=dict(d)
json.dump({c:{str(k):v for k,v in d.items()} for c,d in F.items()},open('fd.json','w'))
print('munten',len(F),'dagen',max(len(d) for d in F.values()))
for X in(.1,.2,.4):
  for hold in(3,7):
    E=[]
    for c,d in F.items():
        ds=sorted(d)[1:-1];i=1
        while i+hold<len(ds):
            z=d[ds[i]][0]-d[ds[i]][1]
            if abs(z)>=X:
                s=1 if z>0 else -1;E.append((ds[i],sum(s*(d[q][0]-d[q][1]) for q in ds[i+1:i+1+hold]),c));i+=hold+1
            else:i+=1
    if len(E)>3:
        n=[e[1]-.25 for e in E];print(f'verschil gisteren >= {X}%/dag, {hold}d aanhouden: n={len(E)} munten {len({e[2] for e in E})} funding bruto {S.mean(e[1] for e in E):+.2f}% netto na 0,25%: gem {S.mean(n):+.2f} med {S.median(n):+.2f} win {sum(x>0 for x in n)/len(n):.0%} slechtste {min(n):+.2f}',collections.Counter(e[2] for e in E).most_common(4))
