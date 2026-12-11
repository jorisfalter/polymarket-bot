"""X (Twitter) monitor: key accounts, every minute, LLM-judged, Telegram on market-moving tweets.

Why (Joris 2026-12-03): the post-quantum sell-off started with a tweet by Cloudflare's CEO at 03:25 UTC;
BTC only fell from ~05:00. Two wallets that read X at night traded it within 40 minutes; we read
Google News hourly and were 5 hours late.

Data: twitterapi.io (unofficial, pay per tweet; key TWITTERAPI_KEY in .env). One advanced_search per
minute with since_time, so only new tweets are billed (~$7/month at the minimum charge per call).
Judge: Claude Haiku (Anthropic key), OpenRouter fallback. Score >= ALERT_SCORE -> Telegram;
>= TRIGGER_SCORE -> also queued for the news sentinel. Everything journaled in data/x_tweets.jsonl."""
import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

import httpx
from loguru import logger

DATA = Path(__file__).resolve().parent.parent / "data"
STATE = DATA / "x_monitor.json"
LOG = DATA / "x_tweets.jsonl"
TRIGGERS = DATA / "sentinel_triggers.jsonl"
API = "https://api.twitterapi.io/twitter/tweet/advanced_search"
ALERT_SCORE = 8   # 11/12: score 7 gave 2-5 Telegrams a day (Putin truce words, Cloudflare PQC guidance); 7 still triggers the sentinel
TRIGGER_SCORE = 6

# account -> why we follow it
ACCOUNTS = {
    # tech / AI / security (the 3/12 story)
    "eastdakota": "Cloudflare CEO", "elonmusk": "Musk", "sama": "OpenAI CEO", "DarioAmodei": "Anthropic CEO",
    "AnthropicAI": "Anthropic", "OpenAI": "OpenAI", "GoogleDeepMind": "Google DeepMind", "FiloSottile": "cryptographer",
    "NSAGov": "NSA", "CISAgov": "CISA", "Cloudflare": "Cloudflare", "nvidia": "Nvidia",
    # crypto
    "saylor": "Strategy/MSTR", "cz_binance": "Binance founder", "binance": "Binance", "coinbase": "Coinbase",
    "brian_armstrong": "Coinbase CEO", "HyperliquidX": "Hyperliquid", "VitalikButerin": "Ethereum", "jlopp": "Bitcoin dev (quantum BIP)",
    # macro / policy
    "federalreserve": "Fed", "USTreasury": "Treasury", "realDonaldTrump": "Trump", "WhiteHouse": "White House",
    "SECGov": "SEC",
    # commodities (Joris 3/12: oil, gold, silver are tradable on HL xyz at 20-25x)
    "OPECSecretariat": "OPEC", "JavierBlas": "Bloomberg commodities columnist",
    "Amena__Bakr": "OPEC+ reporter (Kpler)", "EIAgov": "US energy statistics (EIA)",
    # cryptography authorities/experts (Joris 3/12: "nieuws van de NSA of andere instanties ... gelijk horen")
    "NIST": "NIST (post-quantum standards)", "BSI_Bund": "German cyber agency BSI",
    "matthew_d_green": "cryptographer (Johns Hopkins)", "adam3us": "Blockstream CEO (Bitcoin)",
    # social-arbitrage stock picks (Joris 7/12; the Dumb Money Discord only relays these tweets)
    "ChrisCamillo": "Chris Camillo (Dumb Money, social-arbitrage stock picker)", "DumbMoneyTV": "Dumb Money (Camillo)",
}
# cryptography story: lower Telegram bar for tracked accounts, plus a search for viral tweets by anyone
CRYPTO_RE = re.compile(r"quantum|ecdsa|secp256k1|elliptic|\becc\b|\brsa\b|cryptograph|encryption|schnorr|satoshi", re.I)
CRYPTO_ALERT = 8   # 5/12: was 5 (35 tweets/day); 11/12: 7 -> 8
VIRAL_Q = ('(quantum OR ECDSA OR secp256k1 OR "post-quantum" OR cryptography OR "elliptic curve" OR RSA) '
           '(bitcoin OR crypto OR NSA OR broken OR cracked OR encryption) min_faves:3000')
# 9/12 (Joris): "Cloudflare hacked." by a random 87k account moved NET -9% after hours; we follow fixed
# accounts only. Second viral search: company-trouble words by ANYONE, >=2000 likes.
VIRAL_STOCK_Q = ('(hacked OR breach OR outage OR "data leak" OR bankrupt OR bankruptcy OR fraud OR "short report" '
                 'OR halted OR "trading halt" OR "SEC investigation" OR subpoena OR recall OR "going concern" OR raid) '
                 '(stock OR shares OR $NET OR company OR CEO OR down) min_faves:2000')
VIRAL_EVERY = 900   # s; window of 3 h, tweets reported once

PROMPT = """You screen tweets for a trader who trades crypto (BTC, ETH, SOL, alts), US stocks,
commodities (oil WTI/Brent, gold, silver, copper, natgas) and Polymarket event markets, often within minutes of news. Context today: on 2026-12-03 the NSA advised an
immediate move to post-quantum cryptography after AI labs disclosed attacks on RSA/elliptic-curve
crypto; Cloudflare's CEO said "assume anything that uses RSA or ECC" is affected; BTC fell 12%.

For each tweet give a market-impact score 0-10:
0-3 routine/noise/jokes/replies without new information; 4-5 relevant but not new;
6-7 new information that could move a market by a few %; 8-10 major new fact (disclosure, hack,
policy decision, emergency upgrade, confirmation or denial of a cryptography break, big buy/sell).
An unverified rumour about a listed company or commodity (hack, outage, fraud, halt, raid) that is clearly
spreading scores 7: rumours move prices before they are confirmed. Start the sentence with "Gerucht:".
Answer with exactly one line per tweet and nothing else, fields separated by " | ":
<tweet id> | <score 0-10> | <assets, comma separated, or -> | <down|up|mixed|none> | <one short sentence in Dutch>

Tweets:
"""


def _key() -> Optional[str]:
    return os.environ.get("TWITTERAPI_KEY")


def _state() -> Dict:
    try:
        return json.loads(STATE.read_text())
    except Exception:
        return {}


def _fetch(since: int) -> List[Dict]:
    # 3/12: one query with 29 accounts gave HTTP 400 (query too long) -> chunks of 15 accounts
    names = list(ACCOUNTS)
    out = []
    for i in range(0, len(names), 15):
        if i:
            time.sleep(6)  # free tier: ~1 request per 5 s (429 otherwise)
        q = " OR ".join(f"from:{a}" for a in names[i:i + 15])
        cursor = None
        for _ in range(3):  # at most 60 new tweets per chunk per minute
            params = {"query": f"({q}) since_time:{since}", "queryType": "Latest"}
            if cursor:
                params["cursor"] = cursor
            r = httpx.get(API, params=params, headers={"X-API-Key": _key()}, timeout=20)
            r.raise_for_status()
            d = r.json()
            out += d.get("tweets", [])
            if not d.get("has_next_page"):
                break
            cursor = d.get("next_cursor")
            time.sleep(5)
    return out


async def _judge(tweets: List[Dict]) -> Dict[str, Dict]:
    from .config import settings
    body = "\n".join(f'- id {t["id"]} @{t["author"]["userName"]} ({ACCOUNTS.get(t["author"]["userName"], "")})'
                     f'{" reply to @" + t["inReplyToUsername"] if t.get("inReplyToUsername") else ""}: '
                     f'{t["text"][:600]}' + (f' [quoting: {t["quoted_tweet"]["text"][:300]}]' if t.get("quoted_tweet") else "")
                     for t in tweets)
    text = None
    async with httpx.AsyncClient(timeout=60) as c:
        if settings.anthropic_api_key:
            try:
                r = await c.post("https://api.anthropic.com/v1/messages",
                                 headers={"x-api-key": settings.anthropic_api_key, "anthropic-version": "2023-06-01"},
                                 json={"model": "claude-haiku-5-5", "max_tokens": 2000,
                                       "messages": [{"role": "user", "content": PROMPT + body}]})
                r.raise_for_status()
                text = "".join(b.get("text", "") for b in r.json()["content"] if b.get("type") == "text")
            except Exception as e:
                logger.warning(f"x_monitor: anthropic judge failed: {str(e)[:200]}")
        if text is None and settings.openrouter_api_key:
            r = await c.post("https://openrouter.ai/api/v1/chat/completions",
                             headers={"Authorization": f"Bearer {settings.openrouter_api_key}"},
                             json={"model": settings.agent_model, "temperature": 0.1,
                                   "messages": [{"role": "user", "content": PROMPT + body}]})
            r.raise_for_status()
            text = r.json()["choices"][0]["message"]["content"]
    out = {}
    for line in (text or "").splitlines():
        parts = [p.strip() for p in line.strip().strip("-* ").split("|")]
        if len(parts) < 5 or not re.fullmatch(r"\d+", parts[0]):
            continue
        try:
            score = int(re.sub(r"\D", "", parts[1]) or 0)
        except ValueError:
            continue
        assets = [a.strip() for a in parts[2].split(",") if a.strip() and a.strip() != "-"]
        out[parts[0]] = {"score": score, "assets": assets, "direction": parts[3], "why": " | ".join(parts[4:])}
    return out


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


LOW_CREDITS = 3000  # ~3 hours at one call per minute


async def _credit_watch(st: Dict, err: Optional[str] = None):
    """Joris 3/12: no card on twitterapi.io, so warn when the credits run low or calls start failing.
    Checked every 15 min (and on any fetch error); one Telegram per state change."""
    from .integrations import send_telegram
    now = time.time()
    if err is None and now - st.get("credits_checked", 0) < 900:
        return
    st["credits_checked"] = now
    try:
        r = httpx.get("https://api.twitterapi.io/oapi/my/info", headers={"X-API-Key": _key()}, timeout=15)
        d = r.json() if r.status_code == 200 else {}
        credits = int(d.get("recharge_credits", 0) or 0) + int(d.get("total_bonus_credits", 0) or 0)
    except Exception:
        credits = None
    st["credits"] = credits
    # 5/12: twitterapi.io gives 503 spells on advanced_search, mixed with good fetches. "err_since" was
    # only cleared on the 15-min throttled path, so it never cleared and flipped dead/ok all day (6/12).
    # Now: "dead" only if no fetch at all succeeded for 60 min (last_ok is set on every good fetch).
    st.pop("err_since", None)
    stuck = bool(err) and now - st.setdefault("last_ok", now) >= 3600
    level = "dead" if stuck or credits == 0 else "low" if credits is not None and credits < LOW_CREDITS else "ok"
    if err and not stuck:
        return  # short outage: keep the current level, say nothing
    if level != st.get("credit_level", "ok"):
        if level == "dead":
            msg = (f"⚠️ <b>X-monitor ligt stil</b>: twitterapi.io geeft fouten of heeft geen tegoed meer "
                   f"({credits if credits is not None else '?'} credits{', fout: ' + err[:120] if err else ''}). "
                   f"Opwaarderen op twitterapi.io ($10 ≈ 6 weken).")
        elif level == "low":
            msg = (f"🪫 <b>X-monitor: tegoed bijna op</b> ({credits:,} credits ≈ {credits // 22 // 60} uur). "
                   f"Opwaarderen op twitterapi.io ($10 ≈ 6 weken).")
        else:
            msg = f"✅ X-monitor werkt weer ({credits:,} credits)."
        await send_telegram(msg, disable_web_page_preview=True)
    st["credit_level"] = level


async def _viral(st: Dict):
    """Prominent tweets by ANY account (last 3 h): the cryptography story (>=3000 likes) and
    company trouble (hack, outage, fraud, halt..., >=2000 likes)."""
    import asyncio
    since = int(time.time()) - 3 * 3600

    def get():
        time.sleep(6)  # free-tier rate limit after the account queries
        out = []
        for i, q in enumerate((VIRAL_Q, VIRAL_STOCK_Q)):
            if i:
                time.sleep(6)
            r = httpx.get(API, params={"query": f"{q} since_time:{since}", "queryType": "Latest"},
                          headers={"X-API-Key": _key()}, timeout=20)
            r.raise_for_status()
            out += r.json().get("tweets", [])
        return out
    tweets = await asyncio.to_thread(get)
    seen = set(st.get("viral_seen", []))
    first = "viral_seen" not in st
    new = [t for t in tweets if t["id"] not in seen and not t.get("isRetweet")]
    st["viral_seen"] = (list(seen) + [t["id"] for t in tweets])[-1000:]
    if first or not new:
        return
    verdict = {}
    for i in range(0, len(new), 8):
        verdict.update(await _judge(new[i:i + 8]))
    from .integrations import send_telegram
    with LOG.open("a") as f:
        for t in new:
            v = verdict.get(str(t["id"]), {})
            score = int(v.get("score", 0) or 0)
            f.write(json.dumps({"ts": datetime.now(timezone.utc).isoformat(), "id": t["id"], "user": t["author"]["userName"],
                                "created": t["createdAt"], "text": t["text"], "url": t.get("url"), "likes": t.get("likeCount"),
                                "score": score, "viral": True, "why": v.get("why")}) + "\n")
            if score >= TRIGGER_SCORE:
                with TRIGGERS.open("a") as g:
                    g.write(json.dumps({"ts": datetime.now(timezone.utc).isoformat(), "source": "x", "pattern": "viral",
                                        "text": f"VIRAL TWEET @{t['author']['userName']} (score {score}): {t['text'][:500]}"}) + "\n")
            # 9/12: score 6 went to Telegram too (Kalshi + WatcherGuru on the same Google-quantum
            # estimate); now the same bar as account tweets, score 6 only triggers the sentinel.
            if score >= ALERT_SCORE:
                await send_telegram(f"🔥 <b>Viraal</b> @{_esc(t['author']['userName'])} · {t.get('likeCount', 0):,} likes · "
                                    f"score <b>{score}/10</b>\n{_esc(t['text'][:600])}\n<i>{_esc(v.get('why') or '')}</i>\n"
                                    f"<a href=\"{t.get('url')}\">tweet</a>", disable_web_page_preview=True)


async def run_cycle():
    if not _key():
        return
    st = _state()
    now = int(time.time())
    since = st.get("since") or now - 120
    try:
        import asyncio
        tweets = await asyncio.to_thread(_fetch, since - 60)  # 1 min overlap; dedupe by id
    except Exception as e:
        logger.warning(f"x_monitor: fetch failed: {e}")
        await _credit_watch(st, str(e))
        STATE.write_text(json.dumps(st))
        return
    st["last_ok"] = now
    await _credit_watch(st)
    if now - st.get("viral_checked", 0) >= VIRAL_EVERY:
        st["viral_checked"] = now
        try:
            await _viral(st)
        except Exception as e:
            logger.warning(f"x_monitor: viral search failed: {e}")
    seen = set(st.get("seen", []))
    new = [t for t in tweets if t["id"] not in seen and not t.get("isRetweet")]
    st["since"] = now
    st["seen"] = (list(seen) + [t["id"] for t in tweets])[-2000:]
    STATE.write_text(json.dumps(st))
    if not new:
        return
    try:
        verdict = {}
        for i in range(0, len(new), 8):  # small batches: long batches came back with lines missing
            verdict.update(await _judge(new[i:i + 8]))
    except Exception as e:
        logger.warning(f"x_monitor: judge failed: {e}")
        verdict = {}
    from .integrations import send_telegram
    with LOG.open("a") as f:
        for t in sorted(new, key=lambda x: x["id"]):
            v = verdict.get(str(t["id"]), {})
            score = int(v.get("score", 0) or 0)
            rec = {"ts": datetime.now(timezone.utc).isoformat(), "id": t["id"], "user": t["author"]["userName"],
                   "created": t["createdAt"], "text": t["text"], "url": t.get("url"), "views": t.get("viewCount"),
                   "score": score, "assets": v.get("assets"), "direction": v.get("direction"), "why": v.get("why")}
            f.write(json.dumps(rec) + "\n")
            if score >= TRIGGER_SCORE:
                with TRIGGERS.open("a") as g:
                    g.write(json.dumps({"ts": rec["ts"], "source": "x", "pattern": "tweet",
                                        "text": f"TWEET @{rec['user']} (score {score}): {t['text'][:500]}"}) + "\n")
            need = CRYPTO_ALERT if CRYPTO_RE.search(t["text"]) else ALERT_SCORE
            if t.get("inReplyToUsername"):
                need = max(need, 8)  # replies are commentary; only very strong ones
            last = st.setdefault("tg_last", {})
            if score >= need and score < 9 and now - last.get(rec["user"], 0) < 2 * 3600:
                continue  # one Telegram per account per 2 h unless score >= 9
            if score >= need:
                last[rec["user"]] = now
                STATE.write_text(json.dumps(st))
                arrow = {"down": "📉", "up": "📈", "mixed": "↕️"}.get(v.get("direction"), "")
                msg = (f"🐦 <b>@{_esc(rec['user'])}</b> ({_esc(ACCOUNTS.get(rec['user'], ''))}) · score <b>{score}/10</b> "
                       f"{arrow} {_esc(', '.join(v.get('assets') or []))}\n"
                       f"{_esc(t['text'][:700])}\n"
                       f"<i>{_esc(v.get('why') or '')}</i>\n<a href=\"{t.get('url')}\">tweet</a>")
                await send_telegram(msg, disable_web_page_preview=True)


def get_recent(limit: int = 50) -> List[Dict]:
    try:
        rows = [json.loads(l) for l in LOG.read_text().splitlines() if l.strip()]
    except FileNotFoundError:
        return []
    return rows[-limit:][::-1]
