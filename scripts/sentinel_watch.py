#!/usr/bin/env python3
"""Every 2 min (host cron): decide whether the news sentinel must run NOW instead of at :20.
Triggers (Joris 2026-12-03, after the NSA post-quantum advisory was missed for 13h):
  - a Hacker News story that is hot: >=300 points within 6h of posting, not seen before
  - a new line in data/sentinel_triggers.jsonl (HL alert sent / PM flag), written by the container
Prints the trigger context (empty = nothing to do). Max 24 triggered runs per UTC day."""
import json
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

STATE = Path("/home/app/sentinel/watch_state.json")
TRIG = Path("/opt/polymarket-insider/data/sentinel_triggers.jsonl")
MAX_RUNS_PER_DAY = 24


def main():
    st = json.loads(STATE.read_text()) if STATE.exists() else {"hn_seen": [], "trig_offset": None, "runs": {}}
    out = []
    # container triggers (first run: start at the end, don't replay history)
    size = TRIG.stat().st_size if TRIG.exists() else 0
    if st.get("trig_offset") is None:
        st["trig_offset"] = size
    elif size > st["trig_offset"]:
        with TRIG.open() as f:
            f.seek(st["trig_offset"])
            for line in f:
                try:
                    out.append("FLAG: " + json.loads(line)["text"])
                except Exception:
                    pass
        st["trig_offset"] = size
    # hot HN stories
    try:
        req = urllib.request.Request("https://hn.algolia.com/api/v1/search?tags=front_page&hitsPerPage=30",
                                     headers={"User-Agent": "Mozilla/5.0"})
        hits = json.loads(urllib.request.urlopen(req, timeout=15).read())["hits"]
        now = time.time()
        first = not st.get("hn_init")
        st["hn_init"] = True
        for h in hits:
            age_h = (now - h.get("created_at_i", now)) / 3600
            if h["objectID"] in st["hn_seen"]:
                continue
            if (h.get("points") or 0) >= 300 and age_h <= 6:
                st["hn_seen"].append(h["objectID"])
                if not first:
                    out.append(f"HACKER NEWS HOT: {h['title']} ({h['points']} pts in {age_h:.1f}h, {h.get('url') or ''})")
        st["hn_seen"] = st["hn_seen"][-300:]
    except Exception:
        pass
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    st["runs"] = {day: st["runs"].get(day, 0)}
    if out and st["runs"][day] < MAX_RUNS_PER_DAY:
        st["runs"][day] += 1
        print("\n".join(out[:10]))
    STATE.write_text(json.dumps(st))


if __name__ == "__main__":
    main()
