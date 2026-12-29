import json,urllib.request as u,time,concurrent.futures as cf,re
H={'User-Agent':'Mozilla/5.0'}
S='/tmp/'
syms=set()
for f,c in (('nasdaqlisted',3),('otherlisted',6)):
    t=u.urlopen(u.Request(f'https://www.nasdaqtrader.com/dynamic/SymDir/{f}.txt',headers=H),timeout=60).read().decode().splitlines()
    h=t[0].split('|')
    for l in t[1:-1]:
        r=dict(zip(h,l.split('|')))
        s=r.get('Symbol') or r.get('ACT Symbol'); n=r['Security Name']
        if r.get('ETF')=='Y' or r.get('Test Issue')=='Y' or not re.fullmatch('[A-Z]{1,5}',s) or re.search(r'Warrant|Right|Unit|Preferred|Notes|Depositary Shares, each',n): continue
        syms.add(s)
syms=sorted(syms);print('symbols',len(syms))
def get(s,i,r):
    for k in range(3):
        try: return json.loads(u.urlopen(u.Request(f'https://query1.finance.yahoo.com/v8/finance/chart/{s}?interval={i}&range={r}',headers=H),timeout=20).read())['chart']['result'][0]
        except Exception as e:
            if '404' in str(e): return
            time.sleep(3*(k+1) if '429' in str(e) else 1)
def day(s):
    d=get(s,'1d','3mo')
    if d is None: return s,None
    try:
        q=d['indicators']['quote'][0]
        r=[x for x in zip(d['timestamp'],q['open'],q['high'],q['close'],q['volume']) if None not in x]
        out=[]
        for i in range(10,len(r)):
            p=r[i-1][3];av=sum(x[4] for x in r[i-10:i])/10
            if p>=.3 and r[i][2]/p>=1.2 and r[i][4]*r[i][3]>5e6: out.append((r[i][0],p,av))
        return s,out
    except Exception: return s,None
t0=time.time()
with cf.ThreadPoolExecutor(6) as e: res=list(e.map(day,syms))
bad=sum(o is None for _,o in res)
c={s:o for s,o in res if o};print('fail',bad,'cand',len(c),'days',sum(map(len,c.values())),round(time.time()-t0),'s')
json.dump(c,open(S+'cand.json','w'))
def five(s): return s,get(s,'5m','60d')
with cf.ThreadPoolExecutor(5) as e: z={s:{'ts':d['timestamp'],'q':d['indicators']['quote'][0]} for s,d in e.map(five,c) if d and 'timestamp' in d}
json.dump(z,open(S+'five.json','w'));print('5m',len(z),round(time.time()-t0),'s')
