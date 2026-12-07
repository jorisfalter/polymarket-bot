"""Archive every Reddit post the snapshot cron sees (Joris 2026-12-07: "kan jij ook wallstreetbets
scrapen, en andere communities"). The snapshots (scripts/reddit_snapshot.sh, every 30 min) only
hold the current hot/new lists and get overwritten; this keeps one line per post so we can later
backtest "ticker mention spike -> next 1/5/20 day return" on our own data (Pushshift is gone).
No alerts: WSB alerts were switched off in May 2026 ("ze zijn vervelend").
"""
import json
import time
from pathlib import Path
from typing import Set

from loguru import logger

from .reddit_data import _extract_tickers

SNAP = Path(__file__).resolve().parent.parent / "data" / "reddit"
OUT = Path(__file__).resolve().parent.parent / "data" / "reddit_posts.jsonl"
_seen: Set[str] = set()


def _load_seen():
    if _seen or not OUT.exists():
        return
    for line in OUT.read_text().splitlines():
        try:
            _seen.add(json.loads(line)["id"])
        except Exception:
            pass


def run_cycle():
    _load_seen()
    n = 0
    with OUT.open("a") as f:
        for p in sorted(SNAP.glob("*.json")):
            try:
                kids = (json.loads(p.read_text()) or {}).get("data", {}).get("children", []) or []
            except Exception as e:
                logger.debug(f"reddit_archive {p.name}: {e}")
                continue
            for c in kids:
                d = c.get("data", {}) or {}
                pid = d.get("id")
                if not pid or pid in _seen or d.get("stickied"):
                    continue
                _seen.add(pid)
                title, body = d.get("title", "") or "", d.get("selftext", "") or ""
                f.write(json.dumps({
                    "id": pid, "sub": d.get("subreddit"), "created_utc": d.get("created_utc"),
                    "first_seen": int(time.time()), "title": title[:300], "flair": d.get("link_flair_text"),
                    "score": d.get("score"), "num_comments": d.get("num_comments"),
                    "tickers": sorted(set(_extract_tickers(title + " " + body[:2000]))),
                    "permalink": d.get("permalink"),
                }, ensure_ascii=False) + "\n")
                n += 1
    if n:
        logger.info(f"reddit_archive: {n} new posts")
