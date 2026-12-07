#!/bin/bash
# Daily edge scout: headless Claude searches the web/Reddit for new arbitrage ideas (Joris 2026-12-07).
# Cron (app): 30 6 * * * /opt/polymarket-insider/scripts/edge_scout.sh
# Writes data/edge_ideas.jsonl; Telegram only for strong testable ideas; Friday summary shows the rest.
cd /opt/polymarket-insider || exit 1
mkdir -p /home/app/sentinel
LOG=/home/app/sentinel/edge_scout.log
TOKEN_FILE=/home/app/.claude/sentinel_oauth_token
[ -s "$TOKEN_FILE" ] && export CLAUDE_CODE_OAUTH_TOKEN="$(cat "$TOKEN_FILE")"

OUT=$(claude -p "$(cat scripts/edge_scout.md)

Today is $(date -u +%F)." \
  --model sonnet --max-turns 40 \
  --allowedTools "Bash(sudo reddit-read:*)" "Bash(python3 scripts/send_telegram.py:*)" "Bash(tail:*)" "Bash(cat:*)" "Bash(ls:*)" Read Glob Grep WebSearch WebFetch "Edit(data/edge_ideas.jsonl)" "Write(data/edge_ideas.jsonl)" "Bash(echo:*)" 2>&1)
CODE=$?
{ echo "=== $(date -u +%FT%TZ) exit=$CODE"; echo "$OUT" | tail -20; } >> "$LOG"
