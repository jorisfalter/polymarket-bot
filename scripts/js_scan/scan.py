import json,urllib.request as U,collections,time
def hl(b):
    for i in range(5):
        try: return json.load(U.urlopen(U.Request('https://api.hyperliquid.xyz/info',json.dumps(b).encode(),{'Content-Type':'application/json'}),timeout=20))
        except Exception as e: err=e; time.sleep(5)
    print('fail',b,err)
def get(u): return json.load(U.urlopen(U.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=25))
dex=[None]+[d for d in hl({'type':'perpDexs'}) if d]; rows=[]
for d in dex:
    n=d['name'] if d else ''
    r=hl({'type':'metaAndAssetCtxs','dex':n}); 
    if not r: continue
    for u,c in zip(r[0]['universe'],r[1]):
        if u.get('isDelisted') or not c.get('midPx'): continue
        rows.append(dict(dex=n or 'main',coin=u['name'],b=u['name'].split(':')[-1],mid=float(c['midPx']),mark=float(c['markPx']),orc=float(c['oraclePx']),f=float(c['funding'])*24*365*100,vol=float(c['dayNtlVlm']),oi=float(c['openInterest'])*float(c['markPx']),imp=c.get('impactPxs')))
    time.sleep(.3)
json.dump(rows,open('hl.json','w'))
print('dexes',collections.Counter(r['dex'] for r in rows))
g=collections.defaultdict(list)
for r in rows: g[r['b']].append(r)
print('\n== zelfde onderliggende op meerdere HL-dexes')
out=[]
for b,x in g.items():
    x=[r for r in x if r['vol']>20000]
    if len(x)<2: continue
    x.sort(key=lambda r:r['mid']); fs=[r['f'] for r in x]
    out.append((max(fs)-min(fs),b,(x[-1]['mid']/x[0]['mid']-1)*100,[(r['dex'],r['mid'],round(r['f']),f"{r['vol']/1e6:.2f}M") for r in x]))
for o in sorted(out,reverse=True)[:45]: print(o[1],f'gap {o[2]:.2f}% fund-verschil {o[0]:.0f}%/j',o[3])
try:
    bk={x['symbol']:x for x in get('https://fapi.binance.com/fapi/v1/premiumIndex')}; tk={x['symbol']:float(x['quoteVolume']) for x in get('https://fapi.binance.com/fapi/v1/ticker/24hr')}; fi={x['symbol']:x['fundingIntervalHours'] for x in get('https://fapi.binance.com/fapi/v1/fundingInfo')}
    z=[]
    for r in rows:
        s=bk.get(r['b']+'USDT')
        if not s or r['vol']<200000 or tk.get(r['b']+'USDT',0)<2e6: continue
        bf=float(s['lastFundingRate'])*24/fi.get(r['b']+'USDT',8)*36500; gap=(r['mid']/float(s['markPrice'])-1)*100
        if abs(gap)<25: z.append((abs(r['f']-bf),r['coin'],round(r['f']),round(bf),round(gap,2),f"{r['vol']/1e6:.1f}M"))
    print('\n== HL vs Binance: funding/j HL, Binance, prijsgat%, vol'); [print(q[1:],round(q[0])) for q in sorted(z,reverse=True)[:25]]; print('grootste prijsgat',sorted(z,key=lambda q:-abs(q[4]))[:10])
except Exception as e: print('binance',e)
