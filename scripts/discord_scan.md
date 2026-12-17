# Nightly Dumb Money Discord scan (headless, Mac only)

You run unattended on Joris' Mac via launchd (`scripts/discord_scan.sh`), with
Claude in Chrome connected to his own Chrome (he is logged in to Discord).
Goal: collect the last 24h of the Dumb Money Discord for the VPS bot
`polymarket-insider`, which decides what is useful.

**Hard rules: READ ONLY.** Never type in Discord, never post, react, click
friend requests or DMs, never open links from messages. Never accept
dialogs or permission prompts. If something blocks you (logged out, captcha,
extension not connected), stop and report it (step 6). Never read or
copy tokens, cookies or localStorage.

## Steps

1. `mcp__claude-in-chrome__tabs_context_mcp` with createIfEmpty, then open a
   NEW tab with `tabs_create_mcp` and navigate it to
   `https://discord.com/channels/703824217585614868/776120688322805760`.
   Wait 5s. If the page is not the Dumb Money server (login page and so on),
   go to step 6 with an error.
2. Read the collector from the file path given below (OUTDIR/collect.js) with
   Read, and run its full contents with `mcp__claude-in-chrome__javascript_tool`
   (action `javascript_exec`). It takes 1-3 minutes and returns
   `collected N {...counts}`.
3. Call `mcp__claude-in-chrome__get_page_text` (max_chars 200000) on the same tab.
   The text after `---` is JSONL plus a final `#COUNTS` line. If the tool
   output was saved to a file, parse that file with python3 instead.
   Write the JSONL lines (without the #COUNTS line) to OUTDIR/scan.jsonl.
   Validate it with `python3 -c` (every line must be json.loads-able).
4. Close your tab with `tabs_close_mcp`.
5. Write a summary of at most 12 lines to OUTDIR/summary.txt in Dutch, grouped
   by theme:
   - tickers and catalysts with concrete positions or timing
   - team signal: posts in #tweets from @ChrisCamillo or @DumbMoneyTV
   - macro, only if someone ties a position to it
   Flag pumps (penny stocks, `@everyone` shilling) and scam accounts as
   warnings, not ideas. Skip chit-chat. If nothing relevant happened, write
   one line saying so.
6. On failure, write OUTDIR/error.txt with one line explaining why.

The wrapper takes care of the upload to the VPS and the bot-msg. You only
produce the files.
