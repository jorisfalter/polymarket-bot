import gzip,json,glob,collections,urllib.request as U,time
import numpy as np
def hl(b):
    for i in range(6):
        try: return json.load(U.urlopen(U.Request('https://api.hyperliquid.xyz/info',json.dumps(b).encode(),{'Content-Type':'application/json'}),timeout=20))
        except Exception as e: time.sleep(4)
T=collections.defaultdict(list)
for f in sorted(glob.glob('/data_tape/*.gz')):
    try:
        for l in gzip.open(f,'rt'):
            try: r=json.loads(l)
            except: continue
            sg=1 if r['s']=='B' else -1;T[r['c']].append((r['t'],float(r['px']),float(r['sz']),sg,r['x'] if sg>0 else r['b']))
    except EOFError: pass
for v in T.values(): v.sort(key=lambda z:z[0])
days=8.; pairs=[]
for c in T:
    d,b=c.split(':')
    if d=='xyz' or 'xyz:'+b not in T or len(T[c])<100: continue
    pairs.append((c,'xyz:'+b))
# fees from real fills of the busiest makers/takers
fe=collections.defaultdict(list); wal=collections.Counter()
for c,_ in pairs:
    for z in T[c]: wal[z[4]]+=1
for w,_ in wal.most_common(6):
    for x in hl({'type':'userFills','user':w}) or []:
        if ':' in x['coin']: fe[(x['coin'].split(':')[0],'taker' if x['crossed'] else 'maker')].append(float(x['fee'])/(float(x['px'])*float(x['sz']))*1e4)
    time.sleep(.5)
print('fee bps uit echte fills',{k:(round(float(np.median(v)),2),len(v)) for k,v in fe.items()})
res=[]
for c,x in pairs:
    a=T[c];b=T[x]; tb=np.array([z[0] for z in b]);pb=np.array([z[1] for z in b]);sb=np.array([z[3] for z in b])
    t=np.array([z[0] for z in a]);p=np.array([z[1] for z in a]);q=np.array([z[2] for z in a]);s=np.array([z[3] for z in a]);n=p*q
    B=np.sort(tb[sb>0]);PB=pb[sb>0];S=np.sort(tb[sb<0]);PS=pb[sb<0]
    if len(B)<50 or len(S)<50: continue
    def at(tt):
        i=np.searchsorted(B,tt,side='right')-1;j=np.searchsorted(S,tt,side='right')-1;ok=(i>=0)&(j>=0)
        return (PB[i]+PS[j])/2,ok&(tt-B[i]<60000)&(tt-S[j]<60000),PB[i],PS[j]
    m,ok,_,_=at(t+1000); m2,ok2,_,_=at(t+1000)
    g=(p/m-1)*1e4
    # slow basis: median gap of the preceding 6h, no look-ahead
    base=np.full(len(t),np.nan); idx=np.where(ok)[0]; tg=t[idx];gg=g[idx]
    for k in range(len(t)):
        lo=np.searchsorted(tg,t[k]-6*3600000);hi=np.searchsorted(tg,t[k]-1000)
        if hi-lo>=10: base[k]=np.median(gg[max(lo,hi-400):hi])
    e=s*(g-base); u=ok&~np.isnan(e)&(abs(e)<500)
    if u.sum()<60: continue
    en=e[u];nn=n[u]; # half spread of hedge leg
    nn50=np.minimum(nn,500) # we can only take $500 per fill
    mk=collections.Counter()
    for i in np.where(u)[0]: mk[a[i][4]]+=n[i]
    top=[round(v/nn.sum()*100) for _,v in mk.most_common(3)]
    dd=t[u]//86400000; pos=sum((en[dd==d]*nn[dd==d]).sum()>0 for d in np.unique(dd))
    w=(en*nn).sum()/nn.sum(); bk=hl({'type':'l2Book','coin':c})['levels'];bx=hl({'type':'l2Book','coin':x})['levels'];time.sleep(.2)
    sp=lambda k:(float(k[1][0]['px'])/float(k[0][0]['px'])-1)*1e4 if k[0] and k[1] else float('nan')
    res.append((c,n.sum()/days/1e3,u.mean()*100,w,np.median(en),(en*nn50).sum()/1e4/days,nn50.sum()/days,top,len(mk),pos,len(np.unique(dd)),sp(bk),sp(bx),u.sum()/days))
print('markt | vol/dag k$ | %meetbaar | bruto marge bps gewogen/mediaan | bruto $/dag bij max $500 per fill | top3 makers% #  | dagen+ | spread nu bps / hedge | fills/dag')
for r in sorted(res,key=lambda r:-r[5]): print(f"{r[0]:12s} {r[1]:7.0f} {r[2]:4.0f}% {r[3]:+6.1f}/{r[4]:+6.1f} ${r[5]:6.0f} op ${r[6]/1e3:.0f}k {r[7]} {r[8]} {r[9]}/{r[10]} {r[11]:.1f}/{r[12]:.1f} {r[13]:.0f}")
