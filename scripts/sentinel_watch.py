#!/usr/bin/env python3
"""Every 2 min (host cron): decide whether the news sentinel must run NOW instead of at :20.
Triggers (Joris 2026-12-03, after the NSA post-quantum advisory was missed for 13h):
  - a Hacker News story that is hot: >=300 points within 6h of posting, not seen before
  - a new line in data/sentinel_triggers.jsonl (HL alert sent / PM flag), written by the container
Prints the trigger context (empty = nothing to do). Max 24 triggered runs per UTC day."""
import json
import time
import html
import re
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

STATE = Path("/home/app/sentinel/watch_state.json")
TRIG = Path("/opt/polymarket-insider/data/sentinel_triggers.jsonl")
MAX_RUNS_PER_DAY = 48
# Canary (Joris 3/12, post-quantum/ECC scare): these P2PKH addresses belong to Satoshi-era keys whose
# public keys are on-chain; they have NEVER spent. Any spend = someone has the key or broke ECC.
CANARIES = {"1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa": "genesis-adres van Satoshi",
            "12cbQLTFMXRnSzktFkuoG3eHoMeFtpTu3S": "Satoshi blok 9 (Hal Finney-tx)"}
NEWS_Q = ('("post-quantum" OR "elliptic curve" OR ECDSA OR secp256k1 OR "RSA-2048" OR "quantum" OR '
          '"cryptography") (bitcoin OR crypto OR Google OR Anthropic OR OpenAI OR NSA OR Cloudflare OR '
          'NIST OR CISA OR broken OR cracked OR disclosure) when:1h')
STRONG = ("broken", "cracked", "break", "factored", "disclos", "details", "paper", "emergency", "bip",
          "developers", "satoshi", "stolen", "hack", "exploit", "patch", "upgrade", "confirm", "deny",
          "denies", "clarif", "statement", "not broken", "safe")

# official bodies: a post-quantum headline naming one of these goes to Telegram at once (Joris 3/12)
AGENCY = re.compile(r"\bNSA\b|\bCISA\b|\bNIST\b|GCHQ|\bNCSC\b|\bBSI\b|ANSSI|ENISA|White House|\bSEC\b|"
                    r"Federal Reserve|Treasury|Europol|\bFBI\b|Department of|ministry|government|regulator", re.I)

# rehashes ("NSA urges ...") are ~30/day; only send the agency's own page or a headline with a new action
ACTION = re.compile(r"clarif|den(y|ies|ied)|confirm|statement|directive|order|emergency|updat|second|retract|"
                    r"walks? back|new guidance|deadline|ban|mandat|warns? again|reverses?", re.I)


# 24/12: "CISA Orders Urgent Fixes for Two Quantum CatDV Zero-Days" (Quantum Corp software) came through:
# the headline itself must be about cryptography, "quantum" alone is not enough
CRYPTO_TOPIC = re.compile(r"post-quantum|quantum[- ](comput|safe|resist|proof|threat|attack|break|crack)|"
                          r"elliptic|ECDSA|secp256k1|\bRSA\b|cryptograph|encryption|\bPQC\b|Q-Day", re.I)


def _agency_alert(h: str, st: dict) -> bool:
    m = AGENCY.search(h)
    if not m or not CRYPTO_TOPIC.search(h):
        return False
    official = bool(re.search(r"\(\.gov\)|- (National Security Agency|NIST|CISA|The White House|SEC\.gov)", h))
    if not official and not ACTION.search(h):
        return False
    last = st.setdefault("agency_sent", {})
    k = m.group(0).upper()
    if official:  # 3/12 18:52: an old NSA explainer page ("A Digital Armor") also came through -> need an action word
        return bool(ACTION.search(h) or re.search(r"advis|urg|guidance|releas|announc|warn|alert", h, re.I))
    if time.time() - last.get(k, 0) < 3 * 3600:   # press: one per agency per 3 h; official pages always
        return False
    last[k] = time.time()
    return True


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
    # canaries: spends of never-moved Satoshi-era coins -> Telegram at once, no LLM in between
    for addr, label in CANARIES.items():
        try:
            d = json.loads(urllib.request.urlopen(urllib.request.Request(
                f"https://mempool.space/api/address/{addr}", headers={"User-Agent": "Mozilla/5.0"}), timeout=15).read())
            spent = d["chain_stats"]["spent_txo_count"] + d["mempool_stats"]["spent_txo_count"]
            if spent > st.get("canary", {}).get(addr, 0):
                import subprocess
                subprocess.run(stdout=subprocess.DEVNULL, args=["python3", "scripts/send_telegram.py",
                                f"🚨🚨 <b>SATOSHI-MUNTEN BEWEGEN</b>: {label} <code>{addr}</code> geeft uit "
                                f"({spent} uitgaven, mempool of chain). Iemand heeft de sleutel of ECC is gekraakt. "
                                f"https://mempool.space/address/{addr}"], timeout=30)
                out.append(f"CANARY: never-spent Satoshi-era address {addr} ({label}) just spent coins")
            st.setdefault("canary", {})[addr] = spent
        except Exception:
            pass
    # targeted news on the post-quantum/ECC story: new headlines with a strong word -> sentinel
    try:

        url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
            {"q": NEWS_Q, "hl": "en-US", "gl": "US", "ceid": "US:en"})
        t = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=15
                                   ).read().decode("utf-8", "replace")
        seen = st.setdefault("news_seen", [])
        sent_now = 0
        first_news = not st.get("news_init")
        st["news_init"] = True
        from email.utils import parsedate_to_datetime
        for it in re.findall(r"<item>(.*?)</item>", t, re.S):
            mt = re.search(r"<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", it)
            if not mt:
                continue
            h = html.unescape(mt.group(1))
            # 4/12: Google re-surfaced the NSA joint statement of 2/12 as "new" -> only items < 6 h old
            mp = re.search(r"<pubDate>(.*?)</pubDate>", it)
            try:
                if mp and time.time() - parsedate_to_datetime(mp.group(1)).timestamp() > 6 * 3600:
                    continue
            except Exception:
                pass
            key = h.lower()[:90]
            if "google news" in key or key in seen:
                continue
            seen.append(key)
            if not first_news and sent_now < 4 and _agency_alert(h, st):
                import subprocess
                sent_now += 1
                subprocess.run(stdout=subprocess.DEVNULL, args=["python3", "scripts/send_telegram.py",
                                "🏛️ <b>Instantie, cryptografie-verhaal</b>: " + html.escape(h)], timeout=30)
                out.append("NEWS (official body, post-quantum story): " + h)
            elif not first_news and any(w in key for w in STRONG):
                out.append("NEWS (post-quantum story): " + h)
        st["news_seen"] = seen[-500:]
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
