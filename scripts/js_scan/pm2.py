import json,urllib.request as U,time
def get(u): return json.load(U.urlopen(U.Request(u,headers={'User-Agent':'Mozilla/5.0','Accept':'application/json'}),timeout=30))
ev=[]
for o in range(0,1000,50):
    try: d=get(f'https://gamma-api.polymarket.com/events?closed=false&limit=50&offset={o}&order=volume24hr&ascending=false')
    except Exception as e: print(o,e);break
    ev+=d;time.sleep(.5)
    if len(d)<50:break
json.dump(ev,open('pm.json','w'));a=[];b=[]
for e in ev:
    if not e.get('negRisk'):continue
    m=[x for x in e.get('markets',[]) if x.get('active') and not x.get('closed') and x.get('acceptingOrders')]
    if len(m)<3:continue
    aug=bool(e.get('negRiskAugmented')); r=(aug,e['title'][:55],len(m),round(e.get('volume24hr') or 0),(e.get('endDate') or '')[:10])
    if all(x.get('bestAsk') for x in m): a.append((round(sum(float(x['bestAsk']) for x in m),3),)+r)
    b.append((round(sum(float(x.get('bestBid') or 0) for x in m),3),)+r)
print('events',len(ev),'negrisk',len(b));print('ASK-som laagste, alleen gesloten lijsten');[print(x) for x in sorted(x for x in a if not x[1])[:8]]
print('BID-som hoogste');[print(x) for x in sorted(b,reverse=True)[:8]]
