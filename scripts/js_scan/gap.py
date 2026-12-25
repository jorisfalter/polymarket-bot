# Same underlying on HL (xyz/io/para) and Binance: does the price gap mean-revert, and which leg moves?
import json,urllib.request as U,time,math,statistics as S,collections
def hl(b):
    for i in range(6):
        try:return json.load(U.urlopen(U.Request('https://api.hyperliquid.xyz/info',json.dumps(b).encode(),{'Content-Type':'application/json'}),timeout=20))
        except Exception: time.sleep(8)
def get(u):
    for i in range(3):
        try:return json.load(U.urlopen(U.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=25))
        except Exception: time.sleep(5)
info={s['symbol']:s for s in get('https://fapi.binance.com/fapi/v1/exchangeInfo')['symbols'] if s['status']=='TRADING'}
now=int(time.time()*1000);H=3600000;D={}
for r in json.load(open('hl.json')):
    if r['dex']=='main' or r['vol']<100000: continue
    s=r['b']+'USDT'
    if s not in info or info[s].get('underlyingType')=='COIN':continue
    a={k['t']:(float(k['o']),float(k['v'])*float(k['c'])) for k in hl({'type':'candleSnapshot','req':{'coin':r['coin'],'interval':'1h','startTime':now-200*86400000,'endTime':now}}) or []}
    b={};t=now-200*86400000
    while True:
        k=get(f'https://fapi.binance.com/fapi/v1/klines?symbol={s}&interval=1h&limit=1500&startTime={t}') or []
        for x in k:b[x[0]]=(float(x[1]),float(x[7]))
        if len(k)<1500:break
        t=k[-1][0]+1
    c=sorted(set(a)&set(b))
    if len(c)<300:continue
    D[r['coin']]=[(t,a[t][0],b[t][0],a[t][1],b[t][1]) for t in c]; time.sleep(.35)
json.dump(D,open('gap.json','w')); print('paren',len(D))
rows=[]
for c,v in D.items():
    g=[math.log(x[1]/x[2])*100 for x in v]
    rows.append((S.pstdev(g),c,S.median(g),max(g),min(g),len(v),info[c.split(':')[1]+'USDT']['underlyingType']))
print('grootste schommelingen gat: std, munt, mediaan, max, min, uren, type')
for r in sorted(rows,reverse=True)[:18]:print(*(round(x,2) if isinstance(x,float) else x for x in r))
# rule: gap deviates >X% from trailing 5d median (no look-ahead); enter NEXT hour open, exit when half reverted or 48h
for X in(.5,1,2):
    E=[]
    for c,v in D.items():
        g=[math.log(x[1]/x[2])*100 for x in v];i=120
        while i<len(v)-2:
            m=S.median(g[i-120:i]);d=g[i]-m
            if abs(d)>=X and v[i+1][0]-v[i][0]==H and min(v[i][3],v[i][4])>5000:
                s=1 if d>0 else -1;j=i+1;k=j+1
                while k<len(v)-1 and v[k][0]-v[j][0]<48*H and (g[k]-m)*s>abs(d)/2:k+=1
                k=min(k+1,len(v)-1) # exit one hour after signal
                hlr=-s*(v[k][1]/v[j][1]-1)*100;bnr=s*(v[k][2]/v[j][2]-1)*100
                E.append((v[j][0],hlr+bnr,hlr,bnr,c,(v[k][0]-v[j][0])/H));i=k+1
            else:i+=1
    if len(E)<5:print(X,len(E));continue
    n=[e[1]-.25 for e in E];dd=collections.defaultdict(list)
    for e,y in zip(E,n):dd[e[0]//86400000].append(y)
    w=[S.mean(x) for _,x in sorted(dd.items())];z=len(w)//2
    print(f'drempel {X}%: trades {len(E)} op {len(w)} dagen; netto na 0,25%: gem {S.mean(n):+.2f} med {S.median(n):+.2f} win {sum(x>0 for x in n)/len(n):.0%} | per dag gem {S.mean(w):+.2f} t={S.mean(w)/S.stdev(w)*len(w)**.5:+.1f} helft {S.mean(w[:z]):+.2f}/{S.mean(w[z:]):+.2f} | HL-poot {S.mean(e[2] for e in E):+.2f} BN-poot {S.mean(e[3] for e in E):+.2f} duur {S.mean(e[5] for e in E):.0f}u')
    print('   munten',collections.Counter(e[4] for e in E).most_common(8)); print('   slechtste',[(round(e[1],1),e[4]) for e in sorted(E,key=lambda e:e[1])[:4]])
