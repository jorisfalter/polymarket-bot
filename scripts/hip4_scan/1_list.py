import json,urllib.request as U,collections,time
def hl(b):
    for i in range(5):
        try:return json.load(U.urlopen(U.Request('https://api.hyperliquid.xyz/info',json.dumps(b).encode(),{'Content-Type':'application/json'}),timeout=25))
        except Exception as e:
            err=e;time.sleep(5)
    print('fail',b,err)
o=hl({'type':'outcomeMeta'});json.dump(o,open('oc.json','w'))
print(o['deployers'] if len(str(o['deployers']))<900 else str(o['deployers'])[:900],o['feeScale'])
P=[x for x in o['outcomes'] if any(w in x['name'] for w in('Price','price','binary'))]
print(len(P),collections.Counter((x.get('venue'),x['name']) for x in P))
s=hl({'type':'spotMetaAndAssetCtxs'});ctx={c['coin']:c for c in s[1] if str(c.get('coin','')).startswith('#')}
seen=collections.Counter()
for x in sorted(P,key=lambda x:-float(ctx.get(f"#{x['outcome']}0",{}).get('dayNtlVlm',0))):
    a=ctx.get(f"#{x['outcome']}0");b=ctx.get(f"#{x['outcome']}1")
    if a and seen[x['name']]<14:
        seen[x['name']]+=1;print(x['outcome'],x.get('venue'),x['name'][9:],x['description'],'| vol',a['dayNtlVlm'],b and b['dayNtlVlm'],'mid',a['midPx'],b and b['midPx'])
print('questions',[ {k:(v if len(str(v))<200 else str(v)[:200]) for k,v in q.items()} for q in o['questions'] if 'rice' in q['name']][:4])
ids=[x['outcome'] for x in P];print('id-bereik',min(ids),max(ids))
now=int(time.time()*1000)
for i in (ids[0],max(ids),max(ids)-300,max(ids)-3000,max(ids)-20000,40000):
    k=hl({'type':'candleSnapshot','req':{'coin':f'#{i}0','interval':'1h','startTime':now-120*86400000,'endTime':now}});print(i,k and len(k),k and k[-1]);
    print('  settled',str(hl({'type':'settledOutcome','outcome':i}))[:400])
