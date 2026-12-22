// Dumb Money Discord collector — runs INSIDE the discord.com tab via
// mcp__claude-in-chrome__javascript_tool (see scripts/discord_scan.md).
// Read-only: only scrolls channels and reads the DOM. Never types or posts.
// Result: replaces the page body with one <article><pre> holding JSONL, so
// get_page_text can read it (javascript_tool output is truncated at ~1.5 KB).
// DAYS is substituted by the caller (default 1 for the nightly run).
(async () => {
  const DAYS = __DAYS__;
  const G = '703824217585614868';
  const IDS = {
    'announcements': '776120688322805760', 'tweets': '1103389374093217872',
    'conviction-doc': '727978582013378630', 'conviction-doc-chat': '781207116169740298',
    'trade-ideas-and-research': '712035664161538089', 'trades-ideas-chat': '1501770955427414016',
    'earnings-dates': '802834464056279070', 'stock_trading': '712380611813179478',
    'ai': '1051251340195680398',
  };
  const cutoff = Date.now() - DAYS * 864e5;
  const clean = s => (s || '').replace(/https?:\/\/\S+/g, u => u.split('?')[0]).replace(/\s+/g, ' ').trim();
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const rows = [];
  const counts = {};
  for (const [chan, cid] of Object.entries(IDS)) {
    const a = document.querySelector(`a[href="/channels/${G}/${cid}"]`);
    if (!a) { counts[chan] = 'nolink'; continue; }
    a.click(); await sleep(2500);
    const store = {};
    const grab = () => {
      let last = '', oldest = Infinity;
      document.querySelectorAll('li[id^="chat-messages-"]').forEach(li => {
        const id = li.id.split('-').pop();
        const u = li.querySelector(`[id="message-username-${id}"]`);
        if (u) last = u.innerText.split(/[,\n]/)[0].trim();
        const t = li.querySelector('time')?.getAttribute('datetime') || '';
        const ts = Date.parse(t); if (ts && ts < oldest) oldest = ts;
        const c = li.querySelector(`[id="message-content-${id}"]`)?.innerText || '';
        const emb = [...li.querySelectorAll(`[id="message-accessories-${id}"] article`)].map(x => x.innerText).join(' | ');
        const rep = li.querySelector('[id^="message-reply-context-"]')?.innerText || '';
        if (!store[id]) store[id] = { id, ts: t, author: last,
          text: (clean(c).replace(/\(edited\).*$/, '') + (emb ? ' [embed] ' + clean(emb).slice(0, 600) : '')).slice(0, 900),
          reply_to: clean(rep).slice(0, 160) };
      });
      return oldest;
    };
    const sc = document.querySelector('[class*="messagesWrapper"] [class*="scroller"]');
    // Channels with unread messages open at the first unread, not at the
    // newest: first go down to the present (22/12: #tweets gave 0 rows).
    let stable = 0, lastH = -1;
    for (let i = 0; i < 30 && sc; i++) {
      grab();
      const jump = [...document.querySelectorAll('[class*="jumpToPresent"], [class*="messagesWrapper"] button')]
        .find(b => /jump to present/i.test(b.innerText || b.getAttribute('aria-label') || ''));
      if (jump) { jump.click(); stable = 0; await sleep(1500); continue; }
      sc.scrollTop = sc.scrollHeight; await sleep(1000);
      if (sc.scrollHeight === lastH) { if (++stable >= 2) break; } else stable = 0;
      lastH = sc.scrollHeight;
    }
    let prev = null, same = 0, oldest = grab();
    for (let i = 0; i < 40 && oldest > cutoff && sc; i++) {
      sc.scrollTop = 0; await sleep(1300); oldest = grab();
      if (oldest === prev) { if (++same >= 3) break; } else same = 0;
      prev = oldest;
    }
    const keep = Object.values(store).filter(m => Date.parse(m.ts) >= cutoff);
    counts[chan] = keep.length;
    for (const m of keep) {
      const o = { ts: m.ts, channel: chan, author: m.author, text: m.text,
        link: `https://discord.com/channels/${G}/${cid}/${m.id}`,
        tickers: [...new Set((m.text.match(/\$[A-Z]{1,6}\b/g) || []).map(t => t.slice(1)))] };
      if (m.reply_to) o.reply_to = m.reply_to;
      rows.push(o);
    }
  }
  rows.sort((a, b) => a.ts.localeCompare(b.ts));
  document.body.innerHTML = '<main><article><pre id="dmdump"></pre></article></main>';
  document.getElementById('dmdump').textContent =
    rows.map(r => JSON.stringify(r)).join('\n') + '\n#COUNTS ' + JSON.stringify(counts);
  return 'collected ' + rows.length + ' ' + JSON.stringify(counts);
})()
