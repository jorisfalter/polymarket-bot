import json,urllib.request as U,time,collections
def hl(b,n=2):
    for i in range(n):
        try:return json.load(U.urlopen(U.Request('https://api.hyperliquid.xyz/info',json.dumps(b).encode(),{'Content-Type':'application/json'}),timeout=25))
        except Exception as e: err=e;time.sleep(1.5)
    return None
o=json.load(open('oc.json'));live={x['outcome'] for x in o['outcomes']};now=int(time.time()*1000)
# recently settled 'out' markets: does price history survive?
res=collections.Counter();n=0
for i in range(86400,86440):
    s=hl({'type':'settledOutcome','outcome':i});time.sleep(.15)
    if not s:continue
    sp=s['spec'];k=hl({'type':'candleSnapshot','req':{'coin':f'#{i}0','interval':'1h','startTime':now-3*86400000,'endTime':now}},1);t=hl({'type':'recentTrades','coin':f'#{i}0'},1)
    res[(sp.get('venue'),sp['name'],bool(k),bool(t))]+=1
print('settled: venue,type,candles?,trades?',res)
k=[x for x in o['outcomes'] if x['name']=='template:priceTouch'];print(len(k))
for x in k:
    b=hl({'type':'l2Book','coin':f"#{x['outcome']}0"});c=hl({'type':'candleSnapshot','req':{'coin':f"#{x['outcome']}0",'interval':'1h','startTime':now-120*86400000,'endTime':now}}) or []
    x['book']=b and b['levels'];x['c']=[(q['t'],float(q['c']),float(q['v'])) for q in c];time.sleep(.25)
    d=dict(p.split(':',1) for p in x['description'].split('|'));L=x['book'] or [[],[]]
    print(d['perp'],d['target'],'uren',len(c),'bid/ask',[(l[0]['px'],l[0]['sz']) if l else None for l in L])
json.dump(k,open('touch.json','w'))
