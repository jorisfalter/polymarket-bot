import json,time,statistics as st,collections,bisect
S='/tmp/'
c=json.load(open(S+'cand.json'));z=json.load(open(S+'five.json'))
def stat(x):
    if len(x)<5:return 'n=%d'%len(x)
    m=st.mean(x);return f'n={len(x):4d} gem {m*100:+.2f}% med {st.median(x)*100:+.2f}% raak {sum(v>0 for v in x)/len(x)*100:.0f}% t={m/(st.stdev(x)/len(x)**.5):.1f}'
def dayt(rows):
    g=collections.defaultdict(list)
    for d,v in rows:g[d].append(v)
    x=[st.mean(v) for v in g.values()];return stat(x)
def trail(b,i,k):
    e=b[i][1];hi=e
    for j in range(i,len(b)):
        s=hi*(1-k)
        if b[j][3]<=s: return min(b[j][1],s)/e-1
        hi=max(hi,b[j][2])
    return b[-1][4]/e-1
COST=.01
ev=collections.defaultdict(list)
for s,ds in c.items():
    if s not in z: continue
    q=z[s]['q'];by=collections.defaultdict(list)
    for x in zip(z[s]['ts'],q['open'],q['high'],q['low'],q['close'],q['volume']):
        if None not in x: by[time.strftime('%Y-%m-%d',time.gmtime(x[0]))].append(x)
    for ts,p,av in ds:
        d=time.strftime('%Y-%m-%d',time.gmtime(ts));b=by.get(d)
        if not b or len(b)<40 or av<=0: continue
        for X in (.2,.3,.5):
            cd=cv=0
            for i,x in enumerate(b[:-7]):
                cd+=x[4]*x[5];cv+=x[5]
                if x[4]/p-1>=X and cd>=1e7 and cv>=2*av:
                    n=i+1;e=b[n][1]
                    ev[X].append(dict(d=d,s=s,first=x[0]-b[0][0]<=3600,gap=b[0][1]/p-1>=X*.8,px=e,
                      m30=b[min(n+5,len(b)-1)][4]/e-1,m60=b[min(n+11,len(b)-1)][4]/e-1,close=b[-1][4]/e-1,t5=trail(b,n,.05),t10=trail(b,n,.10),mx=max(y[2] for y in b[n:])/e-1))
                    break
for X in ev:
    E=ev[X];ds=sorted({e['d'] for e in E});mid=ds[len(ds)//2]
    print(f'\n=== trigger +{X*100:.0f}%, events {len(E)}, dagen {len(ds)} {ds[0]}..{ds[-1]}; mediane piek daarna {st.median(e["mx"] for e in E)*100:.1f}%')
    for k in('m30','m60','close','t5','t10'):
        print(k,'bruto',stat([e[k] for e in E]),'| NETTO per dag',dayt([(e['d'],e[k]-COST) for e in E]))
    for nm,f in(('eerste uur',lambda e:e['first']),('later',lambda e:not e['first']),('open al hoog',lambda e:e['gap']),('sprong tijdens dag',lambda e:not e['gap']),('koers<$5',lambda e:e['px']<5),('koers>=$5',lambda e:e['px']>=5),('1e helft',lambda e:e['d']<mid),('2e helft',lambda e:e['d']>=mid)):
        s=[e for e in E if f(e)];print('  ',nm,'| m60',stat([e['m60'] for e in s]),'| close',stat([e['close'] for e in s]),'| t10',stat([e['t10'] for e in s]))
    t=sorted((e['t10'] for e in E),reverse=True);print('t10 zonder beste 5:',stat(t[5:]))
for e in ev[.3]:
    if e['s']=='GPRO':print(e)
