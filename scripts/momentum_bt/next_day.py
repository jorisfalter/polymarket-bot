import json,urllib.request as u,time,statistics as st,collections
T='GPRO GME AMC KOSS BB NOK EXPR BBBY OPEN KSS DNUT RKT CLOV WKHS SNDL TLRY SPCE WISH MVIS SKLZ NKLA RIDE CVNA BYND UPST LCID PLUG FCEL HOOD DJT HIMS MARA RIOT IONQ RGTI QBTS QUBT SOUN BBAI KULR ACHR JOBY LUNR ASTS SMCI PLTR SAVA NVAX OCGN BNGO ATOS CTRM NAKD ZOM IDEX MULN FFIE GOEV HYLN XELA CENN PHUN DWAC BIRD WOLF AEO PTON NEGG IRNT SDC ROOT CLNE UWMC SENS GEVO TTOO CEI PROG AVCT BKKT MMAT TRKA AI UPWK LAZR INDI QS CHPT BLNK RUN SPWR ENPH SRPT NVTS XRX'.split()
def stat(x):
    if len(x)<3:return 'n=%d'%len(x)
    m=st.mean(x);return f'n={len(x)} gem {m*100:+.1f}% med {st.median(x)*100:+.1f}% raak {sum(v>0 for v in x)/len(x)*100:.0f}% t={m/(st.stdev(x)/len(x)**.5):.1f} slechtste {min(x)*100:.0f}% beste {max(x)*100:.0f}%'
ev=[];ok=0
for s in T:
    try: d=json.loads(u.urlopen(u.Request(f'https://query1.finance.yahoo.com/v8/finance/chart/{s}?interval=1d&period1=1577836800&period2={int(time.time())}',headers={'User-Agent':'Mozilla/5.0'}),timeout=20).read())['chart']['result'][0]
    except Exception: continue
    if 'timestamp' not in d: continue
    ok+=1;q=d['indicators']['quote'][0]
    r=[x for x in zip(d['timestamp'],q['open'],q['close'],q['volume'],q['low'],q['high']) if None not in x and x[1]>0]
    last=-99
    for i in range(21,len(r)-5):
        up=r[i][2]/r[i-1][2]-1; av=sum(x[3] for x in r[i-20:i])/20
        if up>=.3 and av>0 and r[i][3]>=5*av and i-last>5 and r[i][2]*r[i][3]>5e6:
            last=i;o=r[i+1][1]
            stop=None
            for j in range(i+1,i+4):
                if r[j][1]<=o*.9: stop=r[j][1]/o-1;break
                if r[j][4]<=o*.9: stop=-.1;break
            if stop is None: stop=r[i+3][2]/o-1
            ev.append(dict(s=s,y=time.gmtime(r[i][0]).tm_year,m=time.strftime('%Y-%m',time.gmtime(r[i][0])),gap=o/r[i][2]-1,d1=r[i+1][2]/o-1,d3=r[i+3][2]/o-1,d5=r[i+5][2]/o-1,stop=stop,rng=r[i+1][5]/r[i+1][4]-1))
    time.sleep(.15)
print('tickers',ok,'events',len(ev))
for k in ('gap','d1','d3','d5','stop'): print(k,stat([e[k] for e in ev]))
print('dagbereik mediaan',st.median(e['rng'] for e in ev))
C=.01
print('stop netto 1% kosten',stat([e['stop']-C for e in ev]))
g=collections.defaultdict(list)
for e in ev:g[e['m']].append(e['stop']-C)
print('per maand geclusterd',stat([st.mean(v) for v in g.values()]))
for y in range(2020,2027): print(y,'d1',stat([e['d1'] for e in ev if e['y']==y]),'| stop',stat([e['stop']-C for e in ev if e['y']==y]))
print('--- eigen koersalarmen (follow = meegaan met beweging)')
a={};o=collections.defaultdict(list)
for l in open('data/move_alerts.jsonl'):
    r=json.loads(l)
    if r['event']=='ALERT': a[r['ts'],r['coin']]=r
    elif r['event']=='OUTCOME' and r.get('follow_pct') is not None: o[r['h']].append((a.get((r['alert_ts'],r['coin']),{}),r['follow_pct']/100))
for h in sorted(o):
    print(h,'u alle',stat([f for _,f in o[h]])); print('   aandelen',stat([f for x,f in o[h] if x.get('kind')=='stock']),'| omhoog',stat([f for x,f in o[h] if x.get('move',0)>0]))
