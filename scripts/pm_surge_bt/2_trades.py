import gzip,json,urllib.request as U,urllib.parse as Q,time,os,sys,concurrent.futures as cf
from datetime import datetime,timezone
S=__import__('os').environ['BT_DIR'].rstrip('/')+'/'   # work dir for the json files
def g(u):
    err=None
    for k in range(6):
        try:
            r=U.urlopen(U.Request(u,headers={"User-Agent":"curl/8.5","Accept":"*/*","Accept-Encoding":"gzip"}),timeout=40);b=r.read();return json.loads(gzip.decompress(b) if b[:2]==b"\x1f\x8b" else b)
        except Exception as e: err=e;time.sleep(2*(k+1))
    raise err
B="https://data-api.polymarket.com/v2/"
D=json.load(open(S+'sg_uni.json'))
EL={'elections','global-elections','midterms','main-election','primaries','world-elections','house-elections','primary-elections','us-presidential-election','movies','box-office','senate-midterms','governor-midterms','nov-4-elections'}
K=[c for c,m in D.items() if not set(m['tags'])&EL and m['op'] and sorted(json.loads(m['op'])) in (['0','1'],)]
done=set()
if os.path.exists(S+'sg_tr.jsonl'): done={json.loads(l)['c'] for l in open(S+'sg_tr.jsonl')}
K=[c for c in K if c not in done]
print('markten',len(K),'events',len({D[c]['ev'] for c in K}),flush=True)
LIM=int(sys.argv[1]) if len(sys.argv)>1 else 500
def one(c):
    cur=None;buys={};px={};n=0;pages=0;trunc=False
    while True:
        d=g(B+f"trades?condition_id={c}&limit={LIM}"+(f"&cursor={Q.quote(cur)}" if cur else ""));pages+=1
        for x in d['data']:
            n+=1;t=x['timestamp'];o=x['outcome'];p=x['price']
            # price path: last trade per 10 min bucket
            b=t//600;q=px.setdefault(o,{})
            if b not in q or t>=q[b][0]: q[b]=(t,p)
            if x['side']=='BUY' and p<=0.35:
                w=x.get('proxy_wallet') or x.get('user')
                buys.setdefault(o,{}).setdefault(w,[]).append((t,p,round(x['size']*p,2)))
        cur=d['pagination'].get('next_cursor')
        if not cur or not d['data']: break
        if pages>=600: trunc=True;break
    out={}
    for o,W in buys.items():
        r=[]
        for w,L in W.items():
            L.sort();t0=L[0][0];e=[z for z in L if z[0]<=t0+21600]
            u=sum(z[2] for z in e);sh=sum(z[2]/z[1] for z in e if z[1]>0)
            r.append((w,t0,round(u/sh,4) if sh else 0,round(u,1),e[-1][0]))
        out[o]=sorted(r,key=lambda z:z[1])
    return dict(c=c,n=n,trunc=trunc,buys=out,px={o:[[a,b[1]] for a,b in sorted(q.items())] for o,q in px.items()})
t0=time.time()
with open(S+'sg_tr.jsonl','a') as f, cf.ThreadPoolExecutor(6) as ex:
    F={ex.submit(one,c):c for c in K};k=0;N=0
    for z in cf.as_completed(F):
        k+=1
        try: r=z.result();N+=r['n'];f.write(json.dumps(r)+'\n');f.flush()
        except Exception as e: print('ERR',F[z][:10],str(e)[:80],flush=True)
        F[z]=None
        if k%25==0: print(k,N,int(time.time()-t0),'s',flush=True)
print('klaar',flush=True)
