import json,collections,statistics as S,math,os,httpx,time
D='/tmp/lf';rows=json.load(open(D+'/rows.json'));FIVE=300000;H=3600000;c=httpx.Client(timeout=20)
hl={u['name'] for u in c.post('https://api.hyperliquid.xyz/info',json={'type':'meta'}).json()['universe'] if not u.get('isDelisted')}
def load(s,t0):
    for p in('','1000','1000000'):
        f=f'{D}/k_{p}{s}USDT_{t0-12*FIVE}_900.json'
        if os.path.exists(f):
            k=json.load(open(f))
            if k and k[0][0]<=t0-6*FIVE: return p+s+'USDT',{x[0]:x for x in k}
def fund(sy,t0):
    f=f'{D}/g_{sy}_{t0}.json'
    if os.path.exists(f): return json.load(open(f))
    for i in range(8):
        r=c.get('https://fapi.binance.com/fapi/v1/fundingRate',params=dict(symbol=sy,startTime=t0,endTime=t0+33*H,limit=100))
        if r.status_code==200: break
        time.sleep(65)
    else: raise SystemExit('funding geblokkeerd')
    time.sleep(.7); v=[(x['fundingTime'],float(x['fundingRate'])) for x in r.json()]; json.dump(v,open(f,'w')); return v
def st(v):
    if len(v)<4: return f'n={len(v)}'
    h=len(v)//2;b=sorted(v)[:-3]; return f'n={len(v):3d} gem {S.mean(v):+5.1f} med {S.median(v):+5.1f} win {sum(x>0 for x in v)/len(v):.0%} t={S.mean(v)/S.stdev(v)*math.sqrt(len(v)):+.1f} helft {S.mean(v[:h]):+.1f}/{S.mean(v[h:]):+.1f} zonder top3 {S.mean(b):+.1f}'
for fam in('A_upbit_list','B_binance_list','x_bithumb_listing'):
  R=[r for r in rows if r['fam']==fam]; seen=collections.defaultdict(list)
  for ent in('5m','30m','volgend uur','2u','4u','8u'):
    out=[];FD=[]
    for r in R:
        t0=r['ms']//FIVE*FIVE; z=load(r['s'],t0)
        if not z: continue
        sy,m=z;b=json.load(open(f'{D}/k_BTCUSDT_{t0-12*FIVE}_900.json'));b={x[0]:x for x in b}
        e={'5m':-(-(r['ms']+FIVE)//FIVE)*FIVE,'30m':t0+6*FIVE,'volgend uur':(r['ms']//H+1)*H,'2u':t0+2*H,'4u':t0+4*H,'8u':t0+8*H}[ent];x=e+24*H
        if e not in m or x not in m or x not in b: continue
        E=float(m[e][1]);stp=next((q for q in range(e,x,FIVE) if q in m and float(m[q][2])>=E*1.2),None);q=stp or x
        px=E*1.22 if stp else float(m[x][1]);p=-(px/E-1)*100+(float(b[q][1])/float(b[e][1])-1)*100-.25
        fd=sum(y for t,y in fund(sy,t0) if e<t<=q)*100; p+=fd; FD.append(fd)
        out.append((r['ms'],r['nid'],p,r['s'] in hl,bool(stp),r['pre'],float(m[e][7])))
    def ep(o):
        g=collections.defaultdict(list)
        for w in o: g[w[1]].append(w)
        return [S.mean(a[2] for a in w) for w in sorted(g.values(),key=lambda w:w[0][0])]
    print(fam,ent.ljust(12),st(ep(out)),'fund %.2f'%S.mean(FD)); print('     HL:',st(ep([o for o in out if o[3]])),'| 2026:',st(ep([o for o in out if time.gmtime(o[0]/1000).tm_year==2026])))
    if ent in('volgend uur','4u'):
        print('   alleen HL-munten ',st(ep([o for o in out if o[3]]))); print('   niet op HL       ',st(ep([o for o in out if not o[3]])))
        for y in range(2023,2027): print('   ',y,st(ep([o for o in out if time.gmtime(o[0]/1000).tm_year==y])))
        print('   stops',sum(o[4] for o in out),'/',len(out),'med 5m-vol $%.0f'%S.median(o[6] for o in out))
