import gzip,json,urllib.request as U,time
from collections import Counter
S=__import__('os').environ['BT_DIR'].rstrip('/')+'/'   # work dir for the json files
def g(u):
    err=None
    for k in range(5):
        try:
            r=U.urlopen(U.Request(u,headers={"User-Agent":"curl/8.5","Accept":"*/*","Accept-Encoding":"gzip"}),timeout=60);b=r.read();return json.loads(gzip.decompress(b) if b[:2]==b"\x1f\x8b" else b)
        except Exception as e: err=e;time.sleep(2*(k+1))
    raise err
seen={};ev=0
BAD={"sports","soccer","esports","nba","nfl","nhl","mlb","tennis","golf","f1","ufc","boxing","cricket","crypto","crypto-prices","weather","up-or-down","mentions","mention-markets","tweets-markets","recurring","games","hide-from-new"}
tags=Counter()
import urllib.parse as Q
cur=None
for pg in range(900):
    d=g("https://gamma-api.polymarket.com/events/keyset?closed=true&end_date_min=2026-01-01T00:00:00Z&end_date_max=2026-12-31T23:59:59Z&volume_min=200000&limit=100"+(f"&after_cursor={Q.quote(cur)}" if cur else ""))
    if pg==0: print([k for k in d])
    es=d['events'];nc=d.get('next_cursor')
    for e in es:
        ev+=1;t={x.get('slug') for x in e.get('tags') or []}
        if t&BAD: continue
        tags.update(t)
        for m in e.get('markets',[]):
            if float(m.get('volumeNum') or m.get('volume') or 0)<200000 or not m.get('closed') or m.get('sportsMarketType') or m.get('gameId'): continue
            
            if not m.get('endDate') or not '2026-01-01'<=m['endDate'][:10]<='2026-12-31': continue
            seen[m['conditionId']]=dict(end=m['endDate'],q=m['question'],vol=float(m.get('volumeNum') or m.get('volume') or 0),op=m.get('outcomePrices'),out=m.get('outcomes'),closed=m.get('closedTime'),start=m.get('startDate'),toks=m.get('clobTokenIds'),ev=e['slug'],tags=sorted(x for x in t if x))
    if pg%10==0: print(pg,ev,len(seen),flush=True)
    if not nc or nc==cur or not es: break
    cur=nc
print('klaar',pg,ev,len(seen),'events',len({v['ev'] for v in seen.values()}))
json.dump(seen,open(S+'sg_uni.json','w'))
print(tags.most_common(50))
