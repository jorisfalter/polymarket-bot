#!/bin/bash
# Nightly Dumb Money Discord scan — runs on Joris' MAC (launchd
# com.joris.dumbmoney-scan), not on the VPS: it needs his logged-in Chrome.
# Headless Claude + Claude in Chrome collects 24h of messages (read-only),
# then this wrapper uploads JSONL to the VPS and pings the VPS bot.
set -u
REPO="$(cd "$(dirname "$0")/.." && pwd)"
DAYS="${1:-1}"
DAY=$(date -u +%F)
OUTDIR="$HOME/Library/Logs/dumbmoney-scan/$DAY"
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
  # Long-lived headless auth (claude setup-token) — the interactive login
  # expires and can't be renewed unattended. File is 600, never in git.
  TOKEN_FILE="$HOME/.claude/dumbmoney_scan_oauth_token"
  [ -s "$TOKEN_FILE" ] && export CLAUDE_CODE_OAUTH_TOKEN="$(cat "$TOKEN_FILE")"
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
