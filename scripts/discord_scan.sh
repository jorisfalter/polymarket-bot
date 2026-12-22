#!/bin/bash
# Nightly Dumb Money Discord scan — runs on Joris' MAC (launchd
# com.joris.dumbmoney-scan), not on the VPS: it needs his logged-in Chrome.
# Headless Claude + Claude in Chrome collects 24h of messages (read-only),
# then this wrapper uploads JSONL to the VPS and pings the VPS bot.
set -u
REPO="$(cd "$(dirname "$0")/.." && pwd)"
DAYS="${1:-1}"
DAY=$(date -u +%F)
BASE="$HOME/Library/Logs/dumbmoney-scan"
OUTDIR="$BASE/$DAY"

# Catch-up: if earlier nights failed, cover everything since the last
# successful scan (max 7 days). 20-21/12 were lost to a missing network.
LAST=$(ls -d "$BASE"/20??-??-?? 2>/dev/null | grep -v "/$DAY\$" | while read d; do
  [ -s "$d/scan.jsonl" ] && basename "$d"; done | tail -1)
if [ -n "$LAST" ]; then
  GAP=$(( ( $(date -u -j -f %F "$DAY" +%s) - $(date -u -j -f %F "$LAST" +%s) ) / 86400 ))
  [ "$GAP" -gt 7 ] && GAP=7
  [ "$GAP" -gt "$DAYS" ] && DAYS=$GAP
fi

# The Mac wakes for launchd before Wi-Fi is up (ENOTFOUND on 20-21/12):
# wait up to 15 min for the API to resolve.
for i in $(seq 1 30); do
  host -W 3 api.anthropic.com >/dev/null 2>&1 && break
  sleep 30
done
LOG="$HOME/Library/Logs/dumbmoney-scan/runs.log"
VPS=app@100.102.30.80
mkdir -p "$OUTDIR"
rm -f "$OUTDIR"/{scan.jsonl,summary.txt,error.txt}
sed "s/__DAYS__/$DAYS/" "$REPO/scripts/discord_collect.js" > "$OUTDIR/collect.js"

# Chrome must be running (we never start it ourselves).
if ! pgrep -xq "Google Chrome"; then
  echo "Chrome draait niet" > "$OUTDIR/error.txt"
else
  cd "$REPO"
  # NO setup-token here: with CLAUDE_CODE_OAUTH_TOKEN the Chrome tools are
  # absent (tested 2026-12-18: 0 vs 20 tools). Uses the normal claude.ai
  # login; when that expires Joris runs `claude auth login` on the Mac.
  unset CLAUDE_CODE_OAUTH_TOKEN
  /Users/joris/.local/bin/claude -p "$(cat scripts/discord_scan.md)

OUTDIR=$OUTDIR" \
    --chrome --model sonnet --max-turns 30 \
    --allowedTools "mcp__claude-in-chrome__*" Read Write "Bash(python3:*)" \
    > "$OUTDIR/claude.out" 2>&1
fi

{
  echo "=== $(date -u +%FT%TZ) days=$DAYS"
  tail -5 "$OUTDIR/claude.out" 2>/dev/null
} >> "$LOG"

if [ -s "$OUTDIR/scan.jsonl" ]; then
  N=$(wc -l < "$OUTDIR/scan.jsonl" | tr -d ' ')
  REMOTE="/opt/polymarket-insider/data/discord_dumbmoney/$DAY.jsonl"
  ssh -o ConnectTimeout=15 $VPS "mkdir -p /opt/polymarket-insider/data/discord_dumbmoney" \
    && scp -q "$OUTDIR/scan.jsonl" "$VPS:$REMOTE"
  { echo "Nachtelijke Dumb Money Discord-scan $DAY: $N berichten (laatste ${DAYS}d) in $REMOTE"; echo;
    cat "$OUTDIR/summary.txt" 2>/dev/null; } \
    | ssh -o ConnectTimeout=15 root@100.102.30.80 'bot-msg polymarket-insider --from mac:polymarket "$(cat)"'
else
  ERR=$(cat "$OUTDIR/error.txt" 2>/dev/null || echo "geen output, zie $OUTDIR/claude.out")
  ssh -o ConnectTimeout=15 root@100.102.30.80 "tg-joris \"polymarket: nachtelijke Discord-scan mislukt: ${ERR//\"/}\""
fi
