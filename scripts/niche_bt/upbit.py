import httpx,json,time
c=httpx.Client(timeout=25,headers={"User-Agent":"Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 Chrome/130 Safari/537.36"})
out=json.load(open('/tmp/lf/upbit.json'));pg=2;bad=0
while bad<6:
    r=c.get("https://api-manager.upbit.com/api/v1/announcements",params={"os":"web","page":pg,"per_page":20,"category":"trade"})
    if r.status_code!=200:
        bad+=1; w=int(r.headers.get("retry-after") or 60); print(pg,r.status_code,w,flush=True); time.sleep(min(w+5,300)); continue
    bad=0; d=r.json()["data"]; out+=d["notices"]; json.dump(out,open('/tmp/lf/upbit.json','w'))
    if not d["notices"] or pg>=d["total_pages"] or d["notices"][-1]["first_listed_at"]<"2023": break
    pg+=1; time.sleep(12)
print("END",len(out),out[-1]["first_listed_at"])
