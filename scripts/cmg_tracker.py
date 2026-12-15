#!/usr/bin/env python3
"""Daily Chipotle grill tracker (Joris 15/12: "bouwen maar"). Paper/research only, no Telegram.

Thesis (consumer lane, 14/12): the new clamshell grills (~2,000 restaurants by end 2026) plus a
fast-growing Reddit complaint wave hurt Q4 comps. Waiting for the Q4 report (late Jan/early Feb)
is too late, so this logs the free early signals once a day:
  - Reddit r/Chipotle: posts last 24h, how many about the grill, their summed score
  - X: tweets last 24h on "chipotle grill" (1 page, ~20 tweets) and their likes
  - Google Trends US (last 3 months): chipotle, chipotle near me, control taco bell
  - App Store rank of the Chipotle app in Food & Drink (top free, US)
  - Wikipedia pageviews (yesterday)
  - Google News headlines on Chipotle traffic/sales/Placer/comps (last day)
Runs on the host (reddit-read needs sudo), cron as `app`. Output: data/cmg_tracker.jsonl.
"""
import http.cookiejar
import json
import os
import re
import subprocess
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "cmg_tracker.jsonl"
GRILL = re.compile(r"grill|plancha|char|teflon|ptfe|clamshell|press", re.I)
UA = "Mozilla/5.0"


def _env(name):
    for line in (ROOT / ".env").read_text().splitlines():
        if line.startswith(name + "="):
            return line.split("=", 1)[1].strip().strip('"')
    return None


def reddit():
    raw = subprocess.run(["sudo", "reddit-read", "Chipotle", "new", "--limit", "100", "--json"],
                         capture_output=True, text=True, timeout=60).stdout
    posts = [c["data"] for c in json.loads(raw)["data"]["children"]]
    cut = time.time() - 86400
    day = [p for p in posts if p["created_utc"] >= cut]
    grill = [p for p in day if GRILL.search(p.get("title", "") + " " + p.get("selftext", "")[:500])]
    return {"posts_24h": len(day), "grill_24h": len(grill),
            "grill_score_24h": sum(p.get("score", 0) for p in grill),
            "sample_capped": len(day) == len(posts),   # 100 new posts all within 24h -> undercount
            "top": sorted(({"t": p["title"][:100], "s": p["score"]} for p in grill), key=lambda x: -x["s"])[:3]}


def x_count():
    key = _env("TWITTERAPI_KEY")
    if not key:
        return None
    since = int(time.time()) - 86400
    q = urllib.parse.urlencode({"query": f'chipotle grill -filter:retweets since_time:{since}', "queryType": "Latest"})
    req = urllib.request.Request("https://api.twitterapi.io/twitter/tweet/advanced_search?" + q,
                                 headers={"X-API-Key": key})
    tw = json.load(urllib.request.urlopen(req, timeout=30)).get("tweets", [])
    return {"tweets_page": len(tw), "likes": sum(t.get("likeCount") or 0 for t in tw),
            "full_page": len(tw) >= 20}


def trends():
    cj = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    op.addheaders = [("User-Agent", UA)]
    op.open("https://trends.google.com/?geo=US", timeout=20).read()
    kws = ["chipotle", "chipotle near me", "taco bell"]
    req = {"comparisonItem": [{"keyword": k, "geo": "US", "time": "today 3-m"} for k in kws],
           "category": 0, "property": ""}
    r = op.open("https://trends.google.com/trends/api/explore?" + urllib.parse.urlencode(
        {"hl": "en-US", "tz": "0", "req": json.dumps(req)}), timeout=20).read().decode()
    w = json.loads(r[r.index("{"):])["widgets"][0]
    r2 = op.open("https://trends.google.com/trends/api/widgetdata/multiline?" + urllib.parse.urlencode(
        {"hl": "en-US", "tz": "0", "req": json.dumps(w["request"]), "token": w["token"]}), timeout=20).read().decode()
    rows = json.loads(r2[r2.index("{"):])["default"]["timelineData"]
    # last complete day + 7d and 28d averages per keyword (values are relative within this query)
    vals = [x["value"] for x in rows if not x.get("isPartial")]
    out = {}
    for i, k in enumerate(kws):
        s = [v[i] for v in vals]
        out[k] = {"last": s[-1], "avg7": round(sum(s[-7:]) / 7, 1), "avg28": round(sum(s[-28:]) / 28, 1),
                  "avg_prev28": round(sum(s[-56:-28]) / 28, 1)}
    return out


def app_rank():
    feed = json.load(urllib.request.urlopen(urllib.request.Request(
        "https://itunes.apple.com/us/rss/topfreeapplications/limit=200/genre=6023/json",
        headers={"User-Agent": UA}), timeout=20))["feed"]["entry"]
    for i, e in enumerate(feed):
        if e["im:name"]["label"].strip().lower() == "chipotle":
            return i + 1
    return None


def wiki():
    d = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y%m%d")
    url = ("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/"
           f"Chipotle_Mexican_Grill/daily/{d}/{d}")
    return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "research-bot/1.0"}),
                                            timeout=20))["items"][0]["views"]


def news():
    q = '"Chipotle" (traffic OR comps OR "same-store" OR Placer OR "foot traffic" OR grill) when:1d'
    t = urllib.request.urlopen(urllib.request.Request("https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": q, "hl": "en-US", "gl": "US", "ceid": "US:en"}), headers={"User-Agent": UA}), timeout=20).read().decode()
    found = re.findall(r"<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", t)
    return [x.strip() for x in found if "Google News" not in x][:5]


def main():
    rec = {"ts": datetime.now(timezone.utc).isoformat()}
    for name, fn in (("reddit", reddit), ("x", x_count), ("trends", trends), ("app_rank", app_rank),
                     ("wiki", wiki), ("news", news)):
        try:
            rec[name] = fn()
        except Exception as e:
            rec[name] = None
            rec.setdefault("errors", {})[name] = str(e)[:150]
    with OUT.open("a") as f:
        f.write(json.dumps(rec) + "\n")
    print(json.dumps(rec)[:1500])


if __name__ == "__main__":
    main()
