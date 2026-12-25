import httpx,json,time,sys,re
D=sys.argv[1]
c=httpx.Client(timeout=25,headers={"User-Agent":"Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 Chrome/130 Safari/537.36"})
def get(u,p):
    for i in range(6):
        r=c.get(u,params=p)
        if r.status_code==200: return r.json()
        time.sleep(15*(i+1))
    raise SystemExit(f"{u} {p} {r.status_code}")
for cat in (48,161):
    out=[];pg=1
    while True:
        d=get("https://www.binance.com/bapi/composite/v1/public/cms/article/list/query",{"type":1,"catalogId":cat,"pageNo":pg,"pageSize":50})
        a=(d["data"]["catalogs"] or [{}])[0].get("articles") or []
        out+=a
        if not a or a[-1]["releaseDate"]<1672531200000 or pg>80: break
        pg+=1; time.sleep(.7)
    json.dump(out,open(f"{D}/binance_{cat}.json","w")); print("binance",cat,len(out),flush=True)
out=[];pg=1;tot=1
while pg<=tot:
    try: d=get("https://api-manager.upbit.com/api/v1/announcements",{"os":"web","page":pg,"per_page":20,"category":"trade"})["data"]
    except SystemExit as e: print("STOP",e); break
    tot=d["total_pages"]; out+=d["notices"]
    if not d["notices"] or d["notices"][-1]["first_listed_at"]<"2023": break
    pg+=1; time.sleep(2.5)
json.dump(out,open(f"{D}/upbit.json","w"),ensure_ascii=False); print("upbit",len(out),out[-1]["first_listed_at"],flush=True)
f=get("https://cryptolisting.ws/data/recent-announcements.json",{}); json.dump(f,open(f"{D}/feed.json","w")); print("feed",len(str(f)))
