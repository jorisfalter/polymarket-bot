import gzip,json,urllib.request as U,time,os,bisect,concurrent.futures as cf
S=__import__('os').environ['BT_DIR'].rstrip('/')+'/'   # work dir for the json files
def g(u):
    err=None
    for k in range(6):
        try:
            r=U.urlopen(U.Request(u,headers={"User-Agent":"curl/8.5","Accept":"*/*","Accept-Encoding":"gzip"}),timeout=40);b=r.read();return json.loads(gzip.decompress(b) if b[:2]==b"\x1f\x8b" else b)
        except Exception as e: err=e;time.sleep(2*(k+1))
    raise err
D=json.load(open(S+'sg_uni.json'));A=[];R2=[];nm=tr=0
def after(px,o,t):
    c=[]
    for q,L in px.items():
        i=bisect.bisect_left(L,[t//600+1,-1])
        if i<len(L): c.append((L[i][0],L[i][1] if q==o else 1-L[i][1]))
    return min(c) if c else None
for l in open(S+'sg_tr.jsonl'):
    r=json.loads(l)
    if r['c'] not in D: continue
    m=D[r['c']];nm+=1;tr+=r['trunc'];win=dict(zip(json.loads(m['out']),map(float,json.loads(m['op']))))
    start=min((L[0][0]*600 for L in r['px'].values()),default=0)
    for o,W in r['buys'].items():
        ts=[w[1] for w in W]
        def rec(t,**k):
            e=after(r['px'],o,t+300)
            if not e or e[0]*600-t>86400: return None
            d={h:after(r['px'],o,t+h*3600) for h in (24,72)}
            return dict(c=r['c'],q=m['q'],ev=m['ev'],o=o,t=t,px=e[1],win=win.get(o),d24=d[24] and d[24][1],d72=d[72] and d[72][1],**k)
        if not r['trunc']:
          last=0
          for i,t in enumerate(ts):
            if t-last<14*86400: continue
            if t-start<3*86400: continue
            a=bisect.bisect_left(ts,t-86400);n=i-a+1
            if n<40: continue
            days=min(7,(t-86400-start)/86400);b=(a-bisect.bisect_left(ts,t-86400-days*86400))/days
            if n>=5*max(b,2):
                x=rec(t,n=n,base=round(b,1),ws=[(w[0],w[1]) for w in W[a:i+1]])
                if x: A.append(x)
                last=t
        for w in W:
            if w[3]>=1000 and w[2]<=.35:
                x=rec(w[4],w=w[0],t0=w[1],usd=w[3],avg=w[2])
                if x: R2.append(x)
print('markten',nm,'afgekapt',tr,'toelopen',len(A),'losse gokken',len(R2),flush=True)
C=json.load(open(S+'sg_age.json')) if os.path.exists(S+'sg_age.json') else {}
need=({w for x in A for w,_ in x['ws']}|{x['w'] for x in R2})-set(C)
print('wallets op te vragen',len(need),flush=True)
def age(w):
    try: d=g(f"https://data-api.polymarket.com/v2/activity?user={w}&limit=1&sortDirection=ASC")['data'];return w,(d[0]['timestamp'] if d else None)
    except Exception: return w,None
t0=time.time()
with cf.ThreadPoolExecutor(8) as ex:
    for k,(w,a) in enumerate(ex.map(age,need)):
        C[w]=a
        if k%2000==0: print(k,int(time.time()-t0),'s',flush=True);json.dump(C,open(S+'sg_age.json','w'))
json.dump(C,open(S+'sg_age.json','w'))
for x in A:
    x['new']=sum(1 for w,t in x['ws'] if C.get(w) and t-C[w]<=86400);x['unk']=sum(C.get(w) is None for w,_ in x['ws']);del x['ws']
for x in R2: x['age']=(x['t0']-C[x['w']]) if C.get(x['w']) else None
json.dump(dict(A=A,R2=R2),open(S+'sg_res.json','w'));print('klaar')
