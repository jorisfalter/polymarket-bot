"""Polymarket insider detector, read straight from Polygon (alerts only, no trading).

Joris 2026-12-01: "laten we de polymarket insider bot terug opzetten, maar nba events zijn
irrelevant". The old detector polled the Data API (latest 500 trades = ~39 seconds) and saw
~14% of trades. Here every fill comes from the exchange contracts' OrderFilled logs.
Research + backtest: docs/research/polymarket-onchain-fills.md.

Rule (backtest: Maduro Jan-2026 found 0x31a5 33h before the news + 2 more; Iran strike 1):
- a wallet BUYs one outcome for >= $5k within 6h, or a longshot (<= 5c) of >= 5,000 shares
  for >= $50;
- the market is not sports and not a short-term crypto price market;
- the wallet is fresh: full history fits in 1,000 actions, first action <= 7 days ago,
  <= 5 markets traded.
Telegram max 5/day; journal data/pm_insider.jsonl; outcome after 24h/72h and at resolution.
"""
from __future__ import annotations

import asyncio
import json
import re
import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Deque, Dict, List, Optional, Tuple

import httpx
from loguru import logger

DATA = Path(__file__).resolve().parent.parent / "data"
JOURNAL = DATA / "pm_insider.jsonl"
STATE = DATA / "pm_chain_state.json"
TOPIC = "0xd543adfd945773f1a62f74f0ee55a5e3b9b1a28262980ba90b1a89f2ea84d8ee"  # OrderFilled (exchange v2)
EXCH = ["0xe111180000d2663c0091e4f400237545b87b996b", "0xe2222d279d744050d28e00520010520000310f59",
        "0xe3333700ca9d93003f00f0f71f8515005f6c00aa"]
RPCS = [("https://polygon.drpc.org", {"topics": [TOPIC]}),
        ("https://polygon-bor-rpc.publicnode.com", {"topics": [TOPIC], "address": EXCH})]
GAMMA = "https://gamma-api.polymarket.com/markets"
DATA_API = "https://data-api.polymarket.com/v2"
CLOB = "https://clob.polymarket.com"

POLL_S = 4
MAX_BLOCKS = 20
BACKFILL_MAX = 1800            # ~1h of Polygon blocks; older gaps are skipped
WINDOW_S = 6 * 3600
MIN_USD = 5000
LONGSHOT_PX = 0.05
LONGSHOT_SHARES = 5000
LONGSHOT_MIN_USD = 20          # Paris CDG wallet: $28 for 14,753 shares
LONGSHOT_TG_MIN_USD = 250      # Telegram only from here; $27 Clarity-Act lottery ticket (1/12) was noise
CONC_RATIO = 5                 # longshot >= 5x the wallet's median other position (Paris pattern)
CONC_HISTORY_CAP = 3000
FAR_LONGSHOT_DAYS = 60         # longshot on a market ending later than this = lottery ticket (2027 elections)
FRESH_DAYS = 7
MAX_MARKETS = 5
HISTORY_CAP = 1000             # more actions than this = not a fresh wallet
DEDUPE_S = 7 * 86400
MAX_ALERTS_PER_DAY = 5
TELEGRAM_LIVE = False          # Joris 1/12: too much noise; detector keeps journaling, weekly summary on Friday
STALE_S = 15 * 60
CRYPTO_RE = re.compile(r"\b(bitcoin|ethereum|solana|xrp|btc|eth|sol|doge|bnb)\b.*\b(up or down|above|below|price|reach|dip|hit)\b", re.I)

_flows: Dict[Tuple[str, str], Deque] = defaultdict(deque)
_checked: Dict[Tuple[str, str], float] = {}
_markets: Dict[str, Optional[Dict]] = {}
_state = {"last_block": None, "last_log_ts": 0.0, "fills": 0, "candidates": 0, "flags": 0, "errors": 0,
          "skipped": defaultdict(int)}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _append(rec: Dict):
    JOURNAL.parent.mkdir(parents=True, exist_ok=True)
    with JOURNAL.open("a") as f:
        f.write(json.dumps(rec) + "\n")


def _read() -> List[Dict]:
    if not JOURNAL.exists():
        return []
    out = []
    for line in JOURNAL.read_text().splitlines():
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    return out


async def _rpc(c: httpx.AsyncClient, method: str, params_fn) -> object:
    last = None
    for url, f in RPCS:
        try:
            r = (await c.post(url, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params_fn(f)})).json()
            if "result" in r:
                return r["result"]
            last = RuntimeError(str(r)[:200])
        except Exception as e:
            last = e
    raise last


def _decode(log: Dict) -> Dict:
    """Each OrderFilled = one order owner's fill (topics[2]); the taker order's own leg has the
    exchange as 'taker' but still the real owner in topics[2], so every party is counted once."""
    d = log["data"][2:]
    w = [d[i:i + 64] for i in range(0, len(d), 64)]
    side, tok, ma, ta = int(w[0], 16), str(int(w[1], 16)), int(w[2], 16) / 1e6, int(w[3], 16) / 1e6
    usdc, shares = (ma, ta) if side == 0 else (ta, ma)
    return {"owner": "0x" + log["topics"][2][-40:], "buy": side == 0, "tok": tok, "usdc": usdc, "shares": shares}


async def _market(c: httpx.AsyncClient, tok: str) -> Optional[Dict]:
    if tok in _markets:
        return _markets[tok]
    m = None
    for extra in ({}, {"closed": "true"}):
        r = await c.get(GAMMA, params={"clob_token_ids": tok, **extra})
        j = r.json() if r.status_code == 200 else []
        if j:
            m = j[0]
            break
    if m:
        ev = (m.get("events") or [{}])[0]
        toks = json.loads(m.get("clobTokenIds") or "[]")
        outs = json.loads(m.get("outcomes") or "[]")
        m = {"question": m.get("question"), "slug": m.get("slug"), "event_slug": ev.get("slug"),
             "condition_id": m.get("conditionId"), "end": m.get("endDate"),
             "outcome": outs[toks.index(tok)] if tok in toks and len(outs) == len(toks) else None,
             "sports": bool(m.get("sportsMarketType") or m.get("gameId")),
             "crypto_short": bool(CRYPTO_RE.search(m.get("question") or "")) or "up-or-down" in (ev.get("seriesSlug") or ""),
             "volume": round(float(m.get("volumeNum") or 0)), "neg_risk": bool(m.get("negRisk"))}
        if not m["sports"] and m["event_slug"]:
            m["sports"] = "sports" in await _event_tags(c, m["event_slug"])
    _markets[tok] = m
    return m


_event_tags_cache: Dict[str, set] = {}
SPORT_TAGS = {"sports", "soccer", "esports", "nba", "nfl", "nhl", "mlb", "tennis", "golf", "f1", "ufc", "boxing", "cricket"}


async def _event_tags(c: httpx.AsyncClient, slug: str) -> set:
    """Season/futures markets (e.g. 'Will Roma win the Champions League?') have no gameId or
    sportsMarketType; the event's tags still say Sports. Any sport tag -> {'sports'}."""
    if slug not in _event_tags_cache:
        tags = set()
        try:
            ev = (await c.get("https://gamma-api.polymarket.com/events", params={"slug": slug})).json()
            tags = {t.get("slug") for t in (ev[0].get("tags") or [])} if ev else set()
        except Exception:
            pass
        _event_tags_cache[slug] = {"sports"} if tags & SPORT_TAGS else tags
    return _event_tags_cache[slug]


async def _wallet(c: httpx.AsyncClient, user: str, cap: int = HISTORY_CAP) -> Optional[Dict]:
    rows, q = [], {"user": user, "limit": 500}
    while True:
        j = (await c.get(f"{DATA_API}/activity", params=q)).json()
        rows += j.get("data", [])
        p = j.get("pagination", {})
        if not p.get("has_more"):
            break
        if len(rows) >= cap:
            return None  # long history = not fresh
        q["cursor"] = p["next_cursor"]
    if not rows:
        return {"age_days": 0.0, "markets": [], "n_actions": 0}
    first = min(r["timestamp"] for r in rows)
    mk, sh = [], defaultdict(float)
    ev_buys, sold = defaultdict(set), set()
    for r in sorted(rows, key=lambda x: x["timestamp"]):
        if r.get("type") == "TRADE" and r.get("title"):
            if r["title"] not in mk:
                mk.append(r["title"])
            if r.get("side") == "BUY":
                sh[r["title"]] += float(r.get("size") or 0)
                ev_buys[r.get("event_slug") or ""].add(r["title"])
            else:
                sold.add(r["title"])
    return {"age_days": round((time.time() - first) / 86400, 2), "markets": mk, "n_actions": len(rows),
            "buy_shares": dict(sh), "event_buys": {k: sorted(v) for k, v in ev_buys.items()}, "sold": sorted(sold)}


def _concentration(w: Dict, question: str, shares: float) -> Optional[float]:
    """This longshot vs the wallet's median BUY size in its other markets (>= 3 needed)."""
    others = sorted(v for k, v in w.get("buy_shares", {}).items() if k != question and v > 0)
    if len(others) < 3:
        return None
    med = others[len(others) // 2]
    return round(shares / med, 1) if med else None


def _recent_flag(user: str, tok: str, j: List[Dict]) -> bool:
    cut = time.time() - DEDUPE_S
    return any(r.get("event") == "FLAG" and r["user"] == user and r["tok"] == tok and r["t"] > cut for r in j)


def _esc(s) -> str:
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# Joris 2026-12-03: the RSA-2048 "Yes" bet (408x the wallet's usual stake, $1k at 1.6c, 3/12 04:04 UTC)
# came 4h before BTC fell 5% on the NSA post-quantum advisory and never reached Telegram. Extreme
# concentration goes to Telegram again, even with TELEGRAM_LIVE off.
CONC_TG_MIN = 100
CONC_TG_MIN_USD = 500
SENTINEL_TRIGGERS = Path(__file__).resolve().parent.parent / "data" / "sentinel_triggers.jsonl"


def _trigger_sentinel(rec: Dict):
    """Queue the flag for the news sentinel (host cron reads this file every 2 min)."""
    if rec["pattern"] == "concentrated_longshot" and (rec.get("concentration") or 0) < 30:
        return
    try:
        with SENTINEL_TRIGGERS.open("a") as f:
            f.write(json.dumps({"ts": rec["ts"], "source": "polymarket", "pattern": rec["pattern"],
                                "text": f"Polymarket {rec['pattern']}: ${rec['usd']:,} on '{rec['question']}' -> "
                                        f"{rec['outcome']} @ {rec['avg_px']}, wallet {rec['wallet_age_days']}d, "
                                        f"concentration {rec.get('concentration')}"}) + "\n")
    except Exception as e:
        logger.warning(f"pm_insider: sentinel trigger failed: {e}")


def _is_gambler(rec: Dict) -> bool:
    """Joris 6/12 ("aliens" $1k at 1.75c, 585x): wallets whose history is mostly 5-min crypto
    'Up or Down' bets have tiny usual stakes, so any normal bet looks 'concentrated'. Journal only.
    Kept: RSA-2048 (3/31 up-down), Fed bets (7/13, 7/17). Dropped: aliens (177/287), Jensen (81/92)."""
    m = rec.get("markets") or []
    return len(m) >= 10 and sum("Up or Down" in x for x in m) / len(m) >= 0.6


async def _alert_conc(rec: Dict):
    try:
        from .integrations import send_telegram
        url = f"https://polymarket.com/event/{rec['event_slug']}" if rec.get("event_slug") else "https://polymarket.com"
        msg = (f"🎯 <b>Polymarket: uitzonderlijk geconcentreerde gok</b>\n"
               f"<b>{_esc(rec['question'])}</b> → <b>{_esc(rec['outcome'])}</b>\n"
               f"${rec['usd']:,} @ {rec['avg_px']*100:.1f}c = <b>{rec['concentration']:.0f}×</b> zijn gewone inzet\n"
               f"Wallet {rec['wallet_age_days']} dagen oud, {len(rec['markets'])} markten\n"
               f"<a href=\"{url}\">markt</a> · <a href=\"https://polymarket.com/profile/{rec['user']}\">wallet</a>\n"
               f"<i>Check het nieuws: wat weet hij?</i>")
        await send_telegram(msg, disable_web_page_preview=True)
    except Exception as e:
        logger.warning(f"pm_insider: telegram failed: {e}")


# Joris 7/12 ("ok doen"): live off missed the big ones ($75.7k Russia-EU NO, $33k Jensen NO).
# Fresh wallet with >= $25k on one non-sport outcome goes to Telegram again, max 3 per day.
BIG_TG_USD = 25_000
BIG_TG_PER_DAY = 3


async def _alert(rec: Dict):
    if not TELEGRAM_LIVE:
        if rec.get("pattern", "fresh_wallet") != "fresh_wallet" or rec["usd"] < BIG_TG_USD:
            return
        if rec["avg_px"] >= 0.90:
            return  # 10/12: $55k NO on "Iran regime falls" @98.8c = parking money for 1%, not knowledge
        today = rec["ts"][:10]
        if sum(1 for r in _read() if r.get("event") == "FLAG" and r.get("pattern", "fresh_wallet") == "fresh_wallet"
               and r["ts"][:10] == today and r["usd"] >= BIG_TG_USD) > BIG_TG_PER_DAY:
            return
    if rec["longshot"] and rec["usd"] < LONGSHOT_TG_MIN_USD:
        return  # journal + page only
    today = rec["ts"][:10]
    if sum(1 for r in _read() if r.get("event") == "FLAG" and r.get("pattern", "fresh_wallet") == "fresh_wallet"
           and r["ts"][:10] == today) > MAX_ALERTS_PER_DAY:
        return
    try:
        from .integrations import send_telegram
        kind = (f"longshot: {rec['shares']:,} shares @ gem. {rec['avg_px']*100:.1f}c "
                f"(${rec['usd']:,} → ${rec['shares']:,} bij gelijk)") if rec["longshot"] else \
               f"${rec['usd']:,} @ gem. {rec['avg_px']*100:.0f}c (→ ${rec['shares']:,} bij gelijk)"
        url = f"https://polymarket.com/event/{rec['event_slug']}" if rec.get("event_slug") else "https://polymarket.com"
        msg = (f"🕵️ <b>Polymarket: verse wallet, grote gok</b>\n"
               f"<b>{_esc(rec['question'])}</b> → <b>{_esc(rec['outcome'])}</b>\n"
               f"{kind}\n"
               f"Wallet {rec['wallet_age_days']} dagen oud, {len(rec['markets'])} markt(en): "
               f"{_esc('; '.join(m[:40] for m in rec['markets'][:4]))}\n"
               f"<a href=\"{url}\">markt</a> · <a href=\"https://polymarket.com/profile/{rec['user']}\">wallet</a>\n"
               f"<i>Alleen detectie; uitkomst volgt.</i>")
        await send_telegram(msg, disable_web_page_preview=True)
    except Exception as e:
        logger.warning(f"pm_insider: telegram failed: {e}")


# Joris 2026-12-27 ("waarom gingen hier geen alarmbellen af"): on 23/12 two brand-new wallets bought $9.8k of
# Cuba longshots 8 minutes apart, two days before the price doubled. Each was judged alone ($5k < BIG_TG_USD) and
# the first was journaled at $500 because its other buys came minutes later. Rule: >= 2 fresh wallets, same theme
# (proper noun in the question), side bought <= 35c, first flags <= 60 min apart, each >= $500 and together >= $5k
# (real purchases re-read 5 min after the flag). Backtest 1-27/12: 2 alarms (Satoshi 5/12, Cuba 23/12); picked
# after seeing Cuba, so not proof. Fed excluded: constant flow of lottery tickets around meetings.
CLUSTER_WIN_S, CLUSTER_PX, CLUSTER_MIN_EACH, CLUSTER_MIN_SUM = 3600, 0.35, 500, 5000
CLUSTER_TG_PER_DAY, CLUSTER_COOLDOWN_S, CLUSTER_DELAY_S = 2, 48 * 3600, 300
CLUSTER_SKIP = {"Fed"}
_THEME_STOP = set("""Will The US U.S. U.S USA Trump Donald President December January February March April June July August
September October November May Yes No By In Of On Before After Over Under Above Below Between How What Which Who When Up
Down Out Ex Prime Minister Secretary State Democratic Republican Democrats Republicans Party House Senate Supreme Court
Leader American United States Presidential Election Nominee More Less Than Any New World Day Week CEO Company Market Cap
IPO FDV Best Top First Next High Low Hit Win And For Bitcoin""".split())
_THEME_ALIAS = {"Cuban": "Cuba", "Iranian": "Iran", "Israeli": "Israel", "Russian": "Russia", "Ukrainian": "Ukraine",
                "Venezuelan": "Venezuela", "Chinese": "China", "Taiwanese": "Taiwan"}
_cluster_tasks: set = set()


def _themes(q: str) -> set:
    out = set()
    for w in re.findall(r"[A-ZÀ-Ý][\w'’À-ÿ.-]*", q or ""):
        w = re.sub(r"['’]s$", "", w).strip(".-")
        if len(w) >= 3 and w not in _THEME_STOP:
            out.add(_THEME_ALIAS.get(w, w))
    return out - CLUSTER_SKIP


def _cluster_candidates(rec: Dict, j: List[Dict]) -> Dict[str, Dict[str, Dict]]:
    """theme -> {wallet: flag} for themes with >= 2 fresh wallets inside the window and no recent alarm."""
    fl = [r for r in j if r.get("event") == "FLAG" and r.get("pattern", "fresh_wallet") == "fresh_wallet"
          and r.get("avg_px") and r["avg_px"] <= CLUSTER_PX and 0 <= rec["t"] - r["t"] <= CLUSTER_WIN_S]
    recent = {t for r in j if r.get("event") == "CLUSTER" and rec["t"] - r["t"] < CLUSTER_COOLDOWN_S for t in r["themes"]}
    out = {}
    for th in _themes(rec["question"]) - recent:
        ws = {r["user"]: r for r in fl if th in _themes(r["question"])}
        ws[rec["user"]] = rec
        if len(ws) >= 2:
            out[th] = ws
    return out


async def _theme_buys(c: httpx.AsyncClient, user: str, th: str, since: float) -> Tuple[float, List[str], Dict[str, Dict]]:
    j = (await c.get(f"{DATA_API}/activity", params={"user": user, "limit": 500})).json()
    usd, qs, toks = 0.0, defaultdict(float), {}
    for x in j.get("data", []):
        if x.get("type") == "TRADE" and x["timestamp"] >= since and x["price"] <= CLUSTER_PX and th in _themes(x.get("title")):
            v = x["usdc_size"] * (1 if x["side"] == "BUY" else -1)
            usd += v
            q = f"{x['title']} → {x['outcome']}"
            qs[q] += v
            toks.setdefault(x["token_id"], {"q": q, "usd": 0.0})["usd"] += v
    return usd, [f"{q}: ${v:,.0f}" for q, v in sorted(qs.items(), key=lambda z: -z[1]) if v > 0], toks


async def _cluster_check(rec: Dict, delay: float = CLUSTER_DELAY_S, send: bool = True) -> Optional[Dict]:
    try:
        if not _cluster_candidates(rec, _read()):
            return None
        await asyncio.sleep(delay)
        async with httpx.AsyncClient(timeout=20) as c:
            for th, ws in _cluster_candidates(rec, _read()).items():
                got, tokens = {}, {}
                for u in ws:
                    usd, qs, toks = await _theme_buys(c, u, th, rec["t"] - 3 * 86400)
                    if usd >= CLUSTER_MIN_EACH:
                        got[u] = (round(usd), qs)
                        for tk, v in toks.items():
                            tokens.setdefault(tk, {"q": v["q"], "usd": 0.0})["usd"] += v["usd"]
                total = sum(v[0] for v in got.values())
                if len(got) < 2 or total < CLUSTER_MIN_SUM:
                    continue
                mins = round((max(ws[u]["t"] for u in got) - min(ws[u]["t"] for u in got)) / 60)
                j = _read()
                sent = sum(1 for r in j if r.get("event") == "CLUSTER" and r["ts"][:10] == _now_iso()[:10] and r.get("sent"))
                out = {"event": "CLUSTER", "ts": _now_iso(), "t": time.time(), "themes": sorted(_themes(rec["question"])),
                       "theme": th, "wallets": {u: v[0] for u, v in got.items()}, "usd": total, "minutes": mins,
                       "bets": {u: v[1] for u, v in got.items()}, "tokens": tokens,
                       "sent": send and sent < CLUSTER_TG_PER_DAY}
                if not send:
                    return out
                _append(out)
                try:   # paper only: $100 per alarm; its 15-min job retries when this fails
                    from .pm_cluster_paper import enter
                    await enter(out)
                except Exception as e:
                    logger.warning(f"pm_insider: cluster paper entry failed: {str(e)[:200]}")
                text = f"{len(got)} fresh wallets bought ${total:,} of longshots on '{th}' within {mins} min: " + \
                       " | ".join(q for v in got.values() for q in v[1][:3])
                with SENTINEL_TRIGGERS.open("a") as f:
                    f.write(json.dumps({"ts": out["ts"], "source": "polymarket", "pattern": "fresh_wallet_cluster",
                                        "text": "Polymarket CLUSTER (judge together, not one by one): " + text}) + "\n")
                if out["sent"]:
                    from .integrations import send_telegram
                    body = "\n\n".join(f"<a href=\"https://polymarket.com/profile/{u}\">wallet {i}</a>, ${v[0]:,}:\n" +
                                       "\n".join("• " + _esc(q) for q in v[1][:4]) for i, (u, v) in enumerate(got.items(), 1))
                    await send_telegram(f"🚨 <b>Polymarket: {len(got)} nieuwe wallets, zelfde gok: {_esc(th)}</b>\n"
                                        f"Samen ${total:,}, binnen {mins} minuten van elkaar\n\n{body}\n\n"
                                        f"<i>Mogelijk voorkennis, geen bewijs. Check het nieuws.</i>", disable_web_page_preview=True)
                return out
    except Exception as e:
        logger.warning(f"pm_insider: cluster check failed: {str(e)[:200]}")
    return None


async def _check(c: httpx.AsyncClient, owner: str, tok: str, usd: float, shares: float, longshot: bool):
    _state["candidates"] += 1
    m = await _market(c, tok)
    why = ("no_market" if not m else "sports" if m["sports"] else "crypto_short" if m["crypto_short"] else None)
    if not why and longshot and usd < MIN_USD and m.get("end"):
        try:
            days = (datetime.fromisoformat(m["end"].replace("Z", "+00:00")) - datetime.now(timezone.utc)).days
            if days > FAR_LONGSHOT_DAYS:
                why = "far_longshot"
        except ValueError:
            pass
    if not why and _recent_flag(owner, tok, _read()):
        why = "already_flagged"
    w = None
    if not why:
        w = await _wallet(c, owner)
        why = ("long_history" if not w else "old_wallet" if w["age_days"] > FRESH_DAYS
               else "many_markets" if len(w["markets"]) > MAX_MARKETS else None)
    if not why and w:
        if m["question"] in w.get("sold", []):
            why = "sold_in_market"  # trades in and out; an insider buys and holds
        elif m.get("neg_risk") and len(w.get("event_buys", {}).get(m["event_slug"] or "", [])) >= 2:
            why = "several_candidates"  # spreads over mutually exclusive outcomes
    pattern, conc = "fresh_wallet", None
    if why in ("old_wallet", "many_markets", "long_history") and longshot:
        # Paris-CDG pattern: a wallet that sprays small longshots, then one far bigger
        w2 = w if w else await _wallet(c, owner, CONC_HISTORY_CAP)
        conc = _concentration(w2, m["question"], shares) if w2 else None
        if conc and conc >= CONC_RATIO:
            w, why, pattern = w2, None, "concentrated_longshot"
            if m["question"] in w.get("sold", []):
                why = "sold_in_market"
            elif m.get("neg_risk") and len(w.get("event_buys", {}).get(m["event_slug"] or "", [])) >= 2:
                why = "several_candidates"
    if why:
        _state["skipped"][why] += 1
        return
    rec = {"event": "FLAG", "pattern": pattern, "concentration": conc, "ts": _now_iso(), "t": time.time(), "user": owner, "tok": tok,
           "question": m["question"], "outcome": m["outcome"], "event_slug": m["event_slug"],
           "condition_id": m["condition_id"], "market_end": m["end"], "market_volume": m["volume"],
           "usd": round(usd), "shares": round(shares), "avg_px": round(usd / shares, 4) if shares else None,
           "longshot": longshot, "wallet_age_days": w["age_days"], "markets": w["markets"], "n_actions": w["n_actions"]}
    _append(rec)
    _state["flags"] += 1
    logger.warning(f"pm_insider FLAG {m['question'][:60]} {m['outcome']} ${usd:,.0f} wallet {w['age_days']}d")
    if pattern == "fresh_wallet":
        await _alert(rec)
        if rec["avg_px"] and rec["avg_px"] <= CLUSTER_PX:
            t = asyncio.create_task(_cluster_check(rec))
            _cluster_tasks.add(t)
            t.add_done_callback(_cluster_tasks.discard)
    elif conc >= CONC_TG_MIN and usd >= CONC_TG_MIN_USD and not _is_gambler(rec):
        await _alert_conc(rec)
    _trigger_sentinel(rec)


# Joris 31/12: brand-new account, >= $5k on one outcome at <= 35c -> followed on paper (pm_fresh_paper).
# Own check, separate from the flags: a wallet flagged at $500 is deduped there and its growth to $5k went unseen.
BIG_FRESH_AGE_D = 1.0
BIG_FRESH_SKIP_TAGS = {"sports", "crypto", "crypto-prices", "weather", "up-or-down", "mentions", "mention-markets",
                       "tweets-markets", "recurring", "games", "elections", "global-elections", "midterms",
                       "main-election", "primaries", "world-elections", "house-elections", "primary-elections",
                       "us-presidential-election", "movies", "box-office", "senate-midterms", "governor-midterms",
                       "nov-4-elections"}
_big_checked: Dict[Tuple[str, str], float] = {}


async def _big_fresh(c: httpx.AsyncClient, owner: str, tok: str, usd: float, shares: float):
    m = await _market(c, tok)
    if not m or m["sports"] or m["crypto_short"]:
        return
    if m["event_slug"] and await _event_tags(c, m["event_slug"]) & BIG_FRESH_SKIP_TAGS:
        return
    if any(r.get("event") == "FRESH_BIG" and r["user"] == owner and r["tok"] == tok for r in _read()):
        return
    w = await _wallet(c, owner)
    if not w or w["age_days"] > BIG_FRESH_AGE_D:
        return
    rec = {"event": "FRESH_BIG", "ts": _now_iso(), "t": time.time(), "user": owner, "tok": tok,
           "question": m["question"], "outcome": m["outcome"], "event_slug": m["event_slug"],
           "condition_id": m["condition_id"], "market_end": m["end"], "market_volume": m["volume"],
           "usd": round(usd), "avg_px": round(usd / shares, 4), "wallet_age_days": w["age_days"]}
    _append(rec)
    try:   # paper only; the 15-min job retries when this fails
        from .pm_fresh_paper import enter
        await enter(rec)
    except Exception as e:
        logger.warning(f"pm_insider: fresh paper entry failed: {str(e)[:200]}")


async def _on_fills(c: httpx.AsyncClient, fills: List[Dict]):
    now = time.time()
    todo, big = [], {}
    for f in fills:
        if not f["buy"] or f["shares"] <= 0:
            continue
        k = (f["owner"], f["tok"])
        dq = _flows[k]
        dq.append((now, f["usdc"], f["shares"]))
        while dq and dq[0][0] < now - WINDOW_S:
            dq.popleft()
        usd = sum(x[1] for x in dq)
        sh = sum(x[2] for x in dq)
        if usd >= MIN_USD and usd / sh <= CLUSTER_PX and (k in big or now - _big_checked.get(k, 0) > 3600):
            _big_checked[k] = now
            big[k] = (usd, sh)
        lo = [x for x in dq if x[2] and x[1] / x[2] <= LONGSHOT_PX]
        lo_sh, lo_usd = sum(x[2] for x in lo), sum(x[1] for x in lo)
        longshot = lo_sh >= LONGSHOT_SHARES and lo_usd >= LONGSHOT_MIN_USD
        if (usd >= MIN_USD or longshot) and now - _checked.get(k, 0) > 3600:
            _checked[k] = now
            todo.append((f["owner"], f["tok"], usd, sum(x[2] for x in dq), longshot))
    for t in todo:
        try:
            await _check(c, *t)
        except Exception as e:
            logger.warning(f"pm_insider: check failed: {str(e)[:200]}")
    for (owner, tok), (usd, sh) in big.items():
        try:
            await _big_fresh(c, owner, tok, usd, sh)
        except Exception as e:
            _big_checked.pop((owner, tok), None)   # retried on the next fill
            logger.warning(f"pm_insider: big-fresh check failed: {str(e)[:200]}")


def _prune():
    cut = time.time() - WINDOW_S
    for k in [k for k, dq in _flows.items() if not dq or dq[-1][0] < cut]:
        del _flows[k]
    for k in [k for k, t in _checked.items() if t < cut]:
        del _checked[k]
    for k in [k for k, t in _big_checked.items() if t < cut]:
        del _big_checked[k]
    if len(_markets) > 20000:
        _markets.clear()


async def run_forever():
    """Background task: poll OrderFilled logs block by block (no gaps, ~4s behind the chain)."""
    try:
        _state["last_block"] = json.loads(STATE.read_text()).get("last_block")
    except Exception:
        pass
    last_save = last_prune = 0.0
    async with httpx.AsyncClient(timeout=30) as c:
        while True:
            try:
                head = int(await _rpc(c, "eth_blockNumber", lambda f: []), 16)
                nxt = _state["last_block"] + 1 if _state["last_block"] else head
                if head - nxt > BACKFILL_MAX:
                    logger.warning(f"pm_insider: gap of {head - nxt} blocks, skipping to head-{BACKFILL_MAX}")
                    nxt = head - BACKFILL_MAX
                if nxt > head:
                    await asyncio.sleep(POLL_S)
                    continue
                to = min(head, nxt + MAX_BLOCKS)
                logs = await _rpc(c, "eth_getLogs", lambda f: [{**f, "fromBlock": hex(nxt), "toBlock": hex(to)}])
                fills = [_decode(l) for l in logs if l.get("topics", [None])[0] == TOPIC]
                _state["fills"] += len(fills)
                if fills:
                    _state["last_log_ts"] = time.time()
                await _on_fills(c, fills)
                _state["last_block"] = to
                if time.time() - last_save > 60:
                    STATE.write_text(json.dumps({"last_block": to}))
                    last_save = time.time()
                if time.time() - last_prune > 600:
                    _prune()
                    last_prune = time.time()
                if to == head:
                    await asyncio.sleep(POLL_S)
            except asyncio.CancelledError:
                raise
            except Exception as e:
                _state["errors"] += 1
                logger.warning(f"pm_insider: poll error: {str(e)[:200]}")
                await asyncio.sleep(10)


async def _price(c: httpx.AsyncClient, r: Dict) -> Tuple[Optional[float], Optional[bool]]:
    """(current price of the flagged outcome, resolved?)"""
    m = (await c.get(GAMMA, params={"clob_token_ids": r["tok"], "closed": "true"})).json() or \
        (await c.get(GAMMA, params={"clob_token_ids": r["tok"]})).json()
    if m:
        toks = json.loads(m[0].get("clobTokenIds") or "[]")
        px = json.loads(m[0].get("outcomePrices") or "[]")
        if r["tok"] in toks and len(px) == len(toks):
            return float(px[toks.index(r["tok"])]), bool(m[0].get("closed"))
    mid = (await c.get(f"{CLOB}/midpoint", params={"token_id": r["tok"]})).json()
    return (float(mid["mid"]) if mid.get("mid") else None), None


async def check_outcomes_and_health():
    """Every 30 min: 24h/72h price of flagged outcomes, resolution, and a stale-feed warning."""
    if _state["last_log_ts"] and time.time() - _state["last_log_ts"] > STALE_S:
        logger.warning(f"pm_insider: no fills for {int(time.time() - _state['last_log_ts'])}s")
    j = _read()
    done = {(r["flag_ts"], r["kind"]) for r in j if r.get("event") == "OUTCOME"}
    now = time.time()
    async with httpx.AsyncClient(timeout=20) as c:
        for r in (x for x in j if x.get("event") == "FLAG"):
            if (r["ts"], "resolved") in done:
                continue
            due = [h for h in (24, 72) if (r["ts"], f"{h}h") not in done and now >= r["t"] + h * 3600]
            try:
                px, resolved = await _price(c, r)
            except Exception:
                continue
            if px is None:
                continue
            kinds = [f"{h}h" for h in due] + (["resolved"] if resolved else [])
            for k in kinds:
                rec = {"event": "OUTCOME", "ts": _now_iso(), "flag_ts": r["ts"], "kind": k, "px": px,
                       "move_pct": round((px / r["avg_px"] - 1) * 100, 1) if r.get("avg_px") else None,
                       "pnl_usd": round(r["shares"] * px - r["usd"]) if k == "resolved" else None}
                _append(rec)
                if k == "resolved" and TELEGRAM_LIVE:
                    try:
                        from .integrations import send_telegram
                        won = px >= 0.99
                        await send_telegram(
                            f"🏁 <b>Polymarket-vlag afgerekend</b>: {_esc(r['question'])} → {_esc(r['outcome'])}: "
                            f"{'✅ gewonnen' if won else '❌ verloren'} (wallet ${rec['pnl_usd']:+,})",
                            disable_web_page_preview=True)
                    except Exception as e:
                        logger.warning(f"pm_insider: telegram failed: {e}")


async def weekly_summary():
    """Friday: one Telegram message with the week's flags (Joris 1/12: stop live alerts, summary at week end)."""
    j = _read()
    since = time.time() - 7 * 86400
    flags = [r for r in j if r.get("event") == "FLAG" and r.get("t", 0) >= since]
    outs = {(r["flag_ts"], r["kind"]): r for r in j if r.get("event") == "OUTCOME"}
    fresh = sorted((r for r in flags if r.get("pattern", "fresh_wallet") == "fresh_wallet"), key=lambda r: -r["usd"])
    conc = sorted((r for r in flags if r.get("pattern") == "concentrated_longshot"),
                  key=lambda r: -(r.get("concentration") or 0))
    # Joris 11/12 "ik snap niets van dat weekoverzicht": one line per lane with a verdict, details on the dashboards.
    res = [outs[(r["ts"], "resolved")] for r in flags if (r["ts"], "resolved") in outs]
    won = sum(1 for o in res if o["px"] >= 0.99)
    lines = [f"• Polymarket-detector: {len(fresh) + len(conc)} vlaggen, {won}/{len(res)} afgerekend gewonnen"
             + (" → ruis, niets te doen" if res and won / len(res) < 0.2 else "")]
    try:
        from .hl_insider import _read as hl_read
        hj = hl_read()
        hl = [r for r in hj if r.get("event") == "FLAG" and r.get("t_ms", 0) >= since * 1000]
        ts = {r["ts"] for r in hl}
        o24 = [r["move_in_flag_direction_pct"] for r in hj
               if r.get("event") == "OUTCOME" and r["flag_ts"] in ts and r["horizon_h"] == 24]
        if o24:
            good = sum(1 for v in o24 if v > 0)
            lines.append(f"• Hyperliquid-vlaggen: {good}/{len(o24)} na 24u goed, gem. {sum(o24) / len(o24):+.1f}%"
                         + (" → muntgooien" if abs(good / len(o24) - 0.5) < 0.15 else ""))
    except Exception as e:
        logger.warning(f"pm_insider: hl weekly failed: {e}")
    try:
        from .funding_short import _read as fs_read
        fs = fs_read()
        ex = [r for r in fs if r["event"] == "EXIT"]
        op = [r for r in fs if r["event"] == "ENTER" and r["week"] not in {e["week"] for e in ex}]
        t = "• Funding-short (papier): "
        if ex:
            avg = sum(e["pnl_pct"] for e in ex) / len(ex)
            t += f"{ex[-1]['week']} {ex[-1]['pnl_pct']:+.1f}%, gem. {avg:+.1f}%/week over {len(ex)} wkn"
        else:
            t += "nog geen week afgerekend"
        if op:
            t += f" ({len(op[-1]['legs'])} shorts lopen)"
        lines.append(t)
    except Exception as e:
        logger.warning(f"pm_insider: funding_short weekly failed: {e}")
    try:
        from .dip_buy import weekly_line as dip_line
        lines.append(dip_line())
    except Exception as e:
        logger.warning(f"pm_insider: dip_buy weekly failed: {e}")
    try:
        from .vol_premium import weekly_line as vp_line
        lines.append(vp_line())
    except Exception as e:
        logger.warning(f"pm_insider: vol_premium weekly failed: {e}")
    try:
        from .hl_follow_paper import weekly_line as hf_line
        lines.append(hf_line())
    except Exception as e:
        logger.warning(f"pm_insider: hl_follow weekly failed: {e}")
    try:
        from .mm_paper import weekly_line as mm_line
        lines.append(mm_line())
    except Exception as e:
        logger.warning(f"pm_insider: mm_paper weekly failed: {e}")
    try:
        from .pm_cluster_paper import weekly_line as cp_line
        lines.append(cp_line())
    except Exception as e:
        logger.warning(f"pm_insider: cluster paper weekly failed: {e}")
    try:
        from .pm_fresh_paper import weekly_line as fp_line
        lines.append(fp_line())
    except Exception as e:
        logger.warning(f"pm_insider: fresh paper weekly failed: {e}")
    try:   # 15/12 (Joris "bouwen maar"): Chipotle grill tracker, until the Q4 report (early Feb 2027)
        import json as _j
        p = Path(__file__).resolve().parent.parent / "data" / "cmg_tracker.jsonl"
        rows = [_j.loads(l) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []
        if rows and datetime.now(timezone.utc) < datetime(2027, 2, 15, tzinfo=timezone.utc):
            wk = [r for r in rows if datetime.fromisoformat(r["ts"]).timestamp() >= since]
            g = [r["reddit"]["grill_24h"] for r in wk if r.get("reddit")]
            tr = (rows[-1].get("trends") or {}).get("chipotle") or {}
            t = "• Chipotle-grill: "
            t += f"Reddit {sum(g) / len(g):.0f} grill-posts/dag" if g else "Reddit n.v.t."
            if tr:
                t += f", Google 'chipotle' 7d {tr['avg7']} vs vorige maand {tr['avg_prev28']}"
            if rows[-1].get("app_rank"):
                t += f", app #{rows[-1]['app_rank']} Food & Drink"
            lines.append(t)
    except Exception as e:
        logger.warning(f"pm_insider: cmg weekly failed: {e}")
    try:
        from .event_trader import _last_by_id
        rows = list(_last_by_id().values())
        cl = [r for r in rows if r["event"] in ("CLOSED", "PAPER_CLOSED") and r.get("cls") != "test_roundtrip"
              and datetime.fromisoformat(r["ts"]).timestamp() >= since]
        opn = [r for r in rows if r["event"] in ("OPEN", "PAPER_OPEN")]
        t = f"• Event-trades: {len(opn)} open, {len(cl)} gesloten"
        rets = [r["ret_pct"] for r in cl if r["event"] == "PAPER_CLOSED"]
        if rets:
            t += f" (gem. {sum(rets) / len(rets):+.1f}%)"
        lines.append(t)
    except Exception as e:
        logger.warning(f"pm_insider: event trader weekly failed: {e}")
    try:
        import json as _j
        from datetime import timedelta
        cut = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
        ideas = [_j.loads(l) for l in (Path(__file__).resolve().parent.parent / "data" / "edge_ideas.jsonl")
                 .read_text().splitlines() if l.strip()]
        ideas = sorted([i for i in ideas if i.get("ts", "") >= cut and i.get("verdict") != "skip"],
                       key=lambda i: -(i.get("score") or 0))
        if ideas and (ideas[0].get("score") or 0) >= 6:
            lines.append(f"• Edge scout: beste idee ({ideas[0].get('score')}/10) {_esc(ideas[0].get('title', ''))[:90]}")
        else:
            lines.append(f"• Edge scout: {len(ideas)} ideeën, geen boven 5/10")
    except Exception as e:
        logger.warning(f"pm_insider: edge ideas weekly failed: {e}")
    msg = "📋 <b>Weekoverzicht</b>\n" + "\n".join(lines)
    try:
        from .integrations import send_telegram
        await send_telegram(msg, disable_web_page_preview=True)
    except Exception as e:
        logger.warning(f"pm_insider: weekly summary failed: {e}")


def get_status() -> Dict:
    j = _read()
    flags = [r for r in j if r.get("event") == "FLAG"]
    outs = [r for r in j if r.get("event") == "OUTCOME"]
    res = [r for r in outs if r["kind"] == "resolved"]
    return {"feed": {"last_block": _state["last_block"], "fills_since_start": _state["fills"],
                     "seconds_since_last_fill": round(time.time() - _state["last_log_ts"]) if _state["last_log_ts"] else None,
                     "candidates_since_start": _state["candidates"], "flags_since_start": _state["flags"],
                     "skipped": dict(_state["skipped"]),
                     "errors": _state["errors"]},
            "n_flags": len(flags), "resolved": len(res), "won": sum(1 for r in res if r["px"] >= 0.99),
            "flags": flags[-50:][::-1], "outcomes": outs[-100:][::-1]}
