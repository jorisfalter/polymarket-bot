# average maker markout per HIP-3 market from our own tape (both wallets known)
import gzip,json,glob,collections,sys,math,urllib.request as U
import numpy as np
def hl(b): return json.load(U.urlopen(U.Request('https://api.hyperliquid.xyz/info',json.dumps(b).encode(),{'Content-Type':'application/json'}),timeout=20))
gm={}
for d in('xyz','io','para','mkts'):
    for u in hl({'type':'meta','dex':d})['universe']: gm[u['name']]=u.get('growthMode')=='enabled'
T=collections.defaultdict(list); days=set()
for f in sorted(glob.glob('/data_tape/*.gz')):
    days.add(f)
    try:
        for l in gzip.open(f,'rt'):
            try: r=json.loads(l)
            except: continue
            sg=1 if r['s']=='B' else -1; T[r['c']].append((r['t'],float(r['px']),float(r['sz']),sg,r['x'] if sg>0 else r['b']))
    except EOFError: pass
nd=len(days); out=[]
for c,v in T.items():
    v.sort(key=lambda z:z[0]); t=np.array([z[0] for z in v]);p=np.array([z[1] for z in v]);q=np.array([z[2] for z in v]);s=np.array([z[3] for z in v]); n=p*q
    if len(v)<300: continue
    # mid proxy = mean of last buy px and last sell px
    lb=np.where(s>0,p,np.nan);ls=np.where(s<0,p,np.nan)
    def ff(a):
        i=np.where(~np.isnan(a),np.arange(len(a)),0);np.maximum.accumulate(i,out=i);return a[i]
    mid=(ff(lb)+ff(ls))/2; r=[]
    dayi=(t//86400000)
    for h in(60,300,1800):
        j=np.searchsorted(t,t+h*1000,side='right')-1; e=s*(p-mid[j])/p*1e4; ok=~np.isnan(e)&(np.abs(e)<2000)&(t+h*1000<=t[-1]); r.append((e[ok]*n[ok]).sum()/n[ok].sum())
        if h==300:
            dd=[(e[ok&(dayi==d)]*n[ok&(dayi==d)]).sum() for d in np.unique(dayi)]
    mk=collections.Counter()
    for z,nn in zip(v,n): mk[z[4]]+=nn
    top=mk.most_common(3); tot=n.sum(); fee=1.5*2*(0.1 if gm.get(c) else 1)
    out.append((c,tot/nd,r,fee,(r[1]-fee)*tot/nd/1e4,[round(a[1]/tot*100) for a in top],len(mk),sum(x>0 for x in dd),len(dd),np.median(n)))
print('markten',len(out),'bestanden',nd,'totaal netto per dag alle makers $%.0f'%sum(o[4] for o in out))
print('markt vol/dag | makermarge bps na 1m/5m/30m | fee | netto $/dag alle makers | aandeel top3 | #makers | dagen+')
for o in sorted(out,key=lambda o:-o[4])[:40]: print(f"{o[0]:16s} ${o[1]/1e3:8.0f}k {o[2][0]:+6.1f}/{o[2][1]:+6.1f}/{o[2][2]:+6.1f} fee {o[3]:.1f} ${o[4]:7.0f} {o[5]} {o[6]} {o[7]}/{o[8]} med ${o[9]:.0f}")
print('slechtste',[(o[0],round(o[2][1],1),round(o[4])) for o in sorted(out,key=lambda o:o[4])[:10]])
