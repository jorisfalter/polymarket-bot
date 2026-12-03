#!/bin/bash
# Cron (app): */2 * * * * /opt/polymarket-insider/scripts/sentinel_watch.sh
# Runs the news sentinel immediately when a hot HN story or a new HL/PM flag appears.
cd /opt/polymarket-insider || exit 1
exec 9>/home/app/sentinel/.lock
flock -n 9 || exit 0          # a sentinel run is busy; the trigger stays queued (offset not lost? see below)
CTX=$(python3 scripts/sentinel_watch.py 2>>/home/app/sentinel/watch.err)
[ -z "$CTX" ] && exit 0
TRIGGER="$CTX" scripts/news_sentinel.sh
