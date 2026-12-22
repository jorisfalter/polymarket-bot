"""Move alert: a Hyperliquid market moves far more than normal -> Telegram with the likely cause.

Why (Joris 2026-12-09, "ik wil dit soort drops niet missen"): on 8/12 xyz:NET fell from $387 to $352.5
(-9%) after the US close on an X rumour ("Cloudflare hacked." @andyyy 22:15 UTC, 87k followers).
Nothing caught it: the X monitor follows ~35 fixed accounts, the sentinel read the story as BTC news,
and the insider detector only looks for fresh wallets.

Price first, cause second: every minute we sample the mark of every liquid HIP-3 market (>= $2M/day)
plus BTC/ETH. Stocks are measured against xyz:XYZ100 (Nasdaq-100), so a market-wide sell-off does not
fire 40 alerts. Trigger: the move over the last 15 or 60 minutes is >= K x the normal 15-minute
standard deviation (3 days of 15m candles) AND above a floor. US cash hours (and Asian-listed names)
use a much higher bar: the real exchange is open, so moves there are mostly the open/close
and get covered by the press anyway; off-hours HL is where moves are first visible.

On a trigger: a targeted X search (company name / cashtag, last 3 h, most-liked) and Google News
headlines, then one Telegram message and a sentinel trigger (the sentinel decides about a paper
rumour trade, class rumor_move in event_trader). Outcomes after 1 h / 4 h / 24 h are journaled
for learning. Calibration on 50 days of 15m candles (73 markets): ~5 alerts/day before bundling;
the NET 8/12 23:30 move fires. Alerts only: no orders.
Journal: data/move_alerts.jsonl."""
import asyncio
import json
import math
import re
import time
import urllib.parse
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

import httpx
from loguru import logger

DATA = Path(__file__).resolve().parent.parent / "data"
LOG = DATA / "move_alerts.jsonl"
NAMES_CACHE = DATA / "move_alert_names.json"
TRIGGERS = DATA / "sentinel_triggers.jsonl"
INFO = "https://api.hyperliquid.xyz/info"
DEXES = ["xyz", "io", "para"]
MIN_VOL = 2_000_000
BENCH = "xyz:XYZ100"
CRYPTO = ["BTC", "ETH"]

K_OFF, F15_OFF, F60_OFF = 6, 0.025, 0.03        # stocks outside US cash hours
K_IN, F15_IN, F60_IN = 9, 0.05, 0.07            # stocks in US cash hours / Asian-listed names
K_MAC, F15_MAC, F60_MAC = 6, 0.02, 0.03         # commodities, FX, indexes, rates
K_CRY, F15_CRY, F60_CRY = 6, 0.02, 0.035        # BTC/ETH
K_COIN = {"xyz:NATGAS": 9}   # 11/12: natgas jumps on every weather-model run (z=6.8 -2.2% was noise)
F15_OPEN, F60_OPEN = 0.08, 0.10                  # stocks in the first 30 min of the US session
# 9/12: 14:33-14:41 UTC gave USAR +5% and +11%, GME +5.2%, MU +5.0% (opening price discovery
# against the overnight HL price, no news); the open is the noisiest half hour of the day.
COOLDOWN_S = 3 * 3600                           # per market, unless the move extends by another floor
MAX_PER_DAY = 5    # 15/12 (Joris: "waarom zoveel tg berichten"): 17 alerts on 14-15/12, was 10
BYPASS_Z = 20      # 10/12: past the cap only exceptional moves (NVDA z=17.7 swallowed 9/12); 15/12: 12 let 12/17 through
MIN_EXT_S = 1800   # 15/12: an extension needs 30 min since the last alert (NET +5.8% then +8.9% 11 min apart)
ALIAS = {"ANTH": "ANT"}


def _under(coin: str) -> str:
    """15/12: xyz:EWY and io:EWY are one market for alerting (EWY gave 4 messages in 30 min)."""
    t = coin.split(":", 1)[-1]
    return ALIAS.get(t, t)
CLUSTER_N = 4                                   # >= 4 markets in one minute -> one bundled message

MACRO = {"JPY", "EUR", "GBP", "XYZ100", "SP500", "KR200", "JP225", "NIFTY", "EWY", "EWJ", "EWZ", "EWT",
         "SMH", "MAGS", "XLE", "XBI", "TLT", "IGV", "GDX", "URNM", "10Y", "30Y", "2Y", "TOTAL2", "OTHERS",
         "BTCD", "BVIV", "GOLD", "SILVER", "CL", "BRENTOIL", "COPPER", "NATGAS", "PLATINUM", "PALLADIUM", "HO"}
LEVERAGED = {"SOXL", "SOXS", "KORU", "TQQQ", "NVDL", "MUU", "SNXX", "DRAM"}   # copies of other markets
ASIA = {"ZHIPU", "MINIMAX", "UNITREE", "CXMT", "KIOXIA", "SKHX", "SKHY", "SMSN", "HYUNDAI", "SOFTBANK",
        "GIGADEV", "KR200", "JP225", "EWY", "CAMBRICON"}
# search terms for X / news when the ticker alone is ambiguous
QUERY = {"BRENTOIL": '"Brent crude" OR "oil price" OR Hormuz', "CL": '"WTI" OR "oil price" OR "crude oil"',
         "NATGAS": '"natural gas" OR "natgas" OR LNG', "GOLD": '"gold price" OR "gold"', "SILVER": '"silver price"',
         "COPPER": '"copper price" OR copper', "PLATINUM": "platinum", "PALLADIUM": "palladium",
         "EUR": '"euro" OR EURUSD OR ECB', "GBP": '"pound" OR GBPUSD OR "Bank of England"', "JPY": '"yen" OR USDJPY OR BOJ',
         "XYZ100": '"Nasdaq" OR "stock market"', "SP500": '"S&P 500" OR "stock market"', "JP225": "Nikkei",
         "KR200": "Kospi", "TLT": '"Treasury yields" OR "bond market"', "10Y": '"10-year yield" OR Treasuries',
         "2Y": '"2-year yield" OR Fed', "30Y": '"30-year yield"', "BTC": "bitcoin", "ETH": "ethereum",
         "ANT": "Anthropic", "ANTH": "Anthropic", "OAI": "OpenAI", "SPCX": "SpaceX", "ZHIPU": "Zhipu",
         "MINIMAX": "MiniMax", "UNITREE": "Unitree", "CXMT": "CXMT", "KIOXIA": "Kioxia", "SKHX": '"SK Hynix"',
         "SKHY": '"SK Hynix"', "SMSN": "Samsung", "CBRS": "Cerebras", "SOFTBANK": "SoftBank", "HYUNDAI": "Hyundai"}

_hist: Dict[str, deque] = {}       # coin -> deque[(ts, value)] of the last ~70 min
_sigma: Dict[str, float] = {}      # coin -> std of 15m log returns (relative to bench for stocks)
_sigma_ts = 0.0
_last: Dict[str, Dict] = {}        # coin -> {"ts", "value"} of the last alert
_day: Dict[str, int] = {}


def _restore():
    """Cooldowns and the daily count survive a restart (a deploy must not re-alert)."""
    try:
        lines = LOG.read_text().splitlines()[-300:]
    except Exception:
        return
    now = time.time()
    sends = set()
    for line in lines:
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("event") != "ALERT":
            continue
        if now - r.get("ts_epoch", 0) < COOLDOWN_S:
            u = _under(r["coin"])
            prev = _last.get(u, {}).get("values", {})
            _last[u] = {"ts": r["ts_epoch"], "values": {**prev, r["coin"]: r.get("value")}, "up": r.get("move", 0) > 0}
        if r.get("sent") and r["ts"] not in sends:   # one Telegram per cluster
            sends.add(r["ts"])
            _day[r["ts"][:10]] = _day.get(r["ts"][:10], 0) + 1


_restore()


def _post(body: Dict):
    for i in range(4):
        try:
            r = httpx.post(INFO, json=body, timeout=20)
            if r.status_code == 200:
                return r.json()
        except Exception:
            pass
        time.sleep(1 + i)
    return None


def _kind(coin: str) -> str:
    sym = coin.split(":")[-1]
    if coin in CRYPTO:
        return "crypto"
    if sym in MACRO:
        return "macro"
    return "stock"


def _us_hours(now: datetime) -> bool:
    m = now.hour * 60 + now.minute
    return now.weekday() < 5 and 14 * 60 + 30 <= m < 21 * 60   # EST; 13:30-20:00 in summer is close enough


def _params(coin: str, now: datetime):
    k = _kind(coin)
    if k == "crypto":
        return K_CRY, F15_CRY, F60_CRY
    if k == "macro":
        return K_COIN.get(coin, K_MAC), F15_MAC, F60_MAC
    m = now.hour * 60 + now.minute
    if now.weekday() < 5 and 14 * 60 + 30 <= m < 15 * 60:
        return K_IN, F15_OPEN, F60_OPEN
    if coin.split(":")[-1] in ASIA or _us_hours(now):
        return K_IN, F15_IN, F60_IN
    return K_OFF, F15_OFF, F60_OFF


def _universe() -> Dict[str, Dict]:
    out = {}
    for dx in DEXES:
        r = _post({"type": "metaAndAssetCtxs", "dex": dx})
        if not r:
            continue
        for a, c in zip(r[0]["universe"], r[1]):
            sym = a["name"].split(":")[-1]
            if a.get("isDelisted") or sym in LEVERAGED:
                continue
            if float(c.get("dayNtlVlm") or 0) >= MIN_VOL or a["name"] == BENCH:
                out[a["name"]] = {"mark": float(c.get("markPx") or 0), "vol": float(c.get("dayNtlVlm") or 0)}
    r = _post({"type": "metaAndAssetCtxs"})
    if r:
        for a, c in zip(r[0]["universe"], r[1]):
            if a["name"] in CRYPTO:
                out[a["name"]] = {"mark": float(c.get("markPx") or 0), "vol": float(c.get("dayNtlVlm") or 0)}
    return {k: v for k, v in out.items() if v["mark"] > 0}


def _refresh_sigma(coins: List[str]):
    """15m candles over 3 days; stocks as a ratio to the Nasdaq-100 perp."""
    global _sigma_ts
    now = int(time.time() * 1000)

    def closes(c):
        r = _post({"type": "candleSnapshot", "req": {"coin": c, "interval": "15m",
                                                     "startTime": now - 3 * 86400 * 1000, "endTime": now}})
        return {x["t"]: float(x["c"]) for x in (r or [])}
    bench = closes(BENCH)
    for c in coins:
        s = closes(c)
        if _kind(c) == "stock":
            s = {t: v / bench[t] for t, v in s.items() if t in bench}
        xs = [s[t] for t in sorted(s)]
        lr = [math.log(b / a) for a, b in zip(xs, xs[1:]) if a > 0 and b > 0]
        if len(lr) >= 100:
            m = sum(lr) / len(lr)
            _sigma[c] = math.sqrt(sum((x - m) ** 2 for x in lr) / (len(lr) - 1))
        time.sleep(0.25)
    _sigma_ts = time.time()
    logger.info(f"move_alert: sigma refreshed for {len(_sigma)} markets")


def _value(coin: str, u: Dict) -> Optional[float]:
    if _kind(coin) == "stock":
        b = u.get(BENCH, {}).get("mark")
        return u[coin]["mark"] / b if b else None
    return u[coin]["mark"]


def _ago(coin: str, secs: int) -> Optional[float]:
    """Value closest to `secs` ago, if we have history that far back (within 2 min)."""
    h = _hist.get(coin)
    if not h:
        return None
    target = time.time() - secs
    best = min(h, key=lambda x: abs(x[0] - target))
    return best[1] if abs(best[0] - target) <= 120 else None


def _name(coin: str) -> str:
    sym = coin.split(":")[-1]
    if sym in QUERY:
        return QUERY[sym]
    cache = {}
    try:
        cache = json.loads(NAMES_CACHE.read_text())
    except Exception:
        pass
    if sym not in cache:
        nm = ""
        try:
            import yfinance as yf
            nm = yf.Ticker(sym).info.get("shortName") or ""
        except Exception:
            pass
        nm = re.sub(r"[,.]?\s+(Inc|Corp|Corporation|Holdings|Ltd|Limited|plc|Co|Company|Group|N\.V|S\.A)\b.*$", "",
                    nm, flags=re.I).strip()
        cache[sym] = nm
        try:
            NAMES_CACHE.write_text(json.dumps(cache, indent=0))
        except Exception:
            pass
    nm = cache.get(sym) or ""
    return f'"{nm}" OR ${sym}' if nm else f"${sym}"


def _x_search(q: str) -> List[Dict]:
    from .x_monitor import API, _key
    if not _key():
        return []
    since = int(time.time()) - 3 * 3600
    try:
        r = httpx.get(API, params={"query": f"({q}) -filter:retweets since_time:{since}", "queryType": "Top"},
                      headers={"X-API-Key": _key()}, timeout=25)
        r.raise_for_status()
        ts = r.json().get("tweets", [])
    except Exception as e:
        logger.warning(f"move_alert: X search failed: {str(e)[:150]}")
        return []
    ts.sort(key=lambda t: -(t.get("likeCount") or 0))
    out = []
    for t in ts[:4]:
        try:
            created = datetime.strptime(t["createdAt"], "%a %b %d %H:%M:%S +0000 %Y").replace(tzinfo=timezone.utc)
        except Exception:
            created = None
        out.append({"user": t["author"]["userName"], "followers": t["author"].get("followers"),
                    "likes": t.get("likeCount"), "created": created.isoformat() if created else None,
                    "text": t["text"][:400], "url": t.get("url")})
    return out


def _news(q: str) -> List[str]:
    names = re.findall(r'"([^"]+)"', q)
    syms = re.findall(r"\$([A-Z0-9]+)", q)
    if names and syms:
        # 22/12: MSTR's name is "Strategy" and matched NYC/CDC "strategy" headlines; require a market word
        q = f'({" OR ".join(chr(34) + n + chr(34) for n in names)}) ({syms[0]} OR stock OR shares)'
    else:
        q = " OR ".join(f'"{n}"' for n in names) if names else q.replace("$", "")
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": f"{q} when:1d", "hl": "en-US", "gl": "US", "ceid": "US:en"})
    try:
        t = httpx.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15).text
    except Exception:
        return []
    found = re.findall(r"<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", t)
    return [x.strip() for x in found if "Google News" not in x][:3]


def _append(rec: Dict):
    with LOG.open("a") as f:
        f.write(json.dumps(rec) + "\n")


def _read() -> List[Dict]:
    if not LOG.exists():
        return []
    out = []
    for line in LOG.read_text().splitlines():
        try:
            out.append(json.loads(line))
        except Exception:
            pass
    return out


def _fmt_px(p: float) -> str:
    return f"{p:,.2f}" if p >= 1 else f"{p:.4g}"


def _age(iso: Optional[str]) -> str:
    if not iso:
        return "?"
    m = int((time.time() - datetime.fromisoformat(iso).timestamp()) / 60)
    return f"{m} min" if m < 90 else f"{m // 60}u{m % 60:02d}"


def _scan(u: Dict) -> List[Dict]:
    now = datetime.now(timezone.utc)
    hits = []
    for c in u:
        v = _value(c, u)
        if v is None:
            continue
        _hist.setdefault(c, deque(maxlen=80)).append((time.time(), v))
        s = _sigma.get(c)
        if not s:
            continue
        k, f15, f60 = _params(c, now)
        best = None
        for w, floor, mult in ((900, f15, 1), (3600, f60, 2)):
            old = _ago(c, w)
            if not old:
                continue
            r = v / old - 1
            if abs(r) >= max(k * s * mult, floor):
                z = abs(r) / (s * mult)
                if not best or z > best["z"]:
                    best = {"coin": c, "win_min": w // 60, "move": r, "z": z, "floor": floor}
        if not best:
            continue
        last = _last.get(_under(c))
        if last and time.time() - last["ts"] < COOLDOWN_S:
            # only again if it moved another full floor beyond the last alert, same direction
            lv = last.get("values", {}).get(c)
            if lv is None or time.time() - last["ts"] < MIN_EXT_S:
                continue
            ext = v / lv - 1
            # 10/12: the extension must be in the direction of the LAST alert; a reversal is not
            # news (silver -2.2%, +2.1%, -2.1%, +2.8% after the Fed gave four messages).
            if not (abs(ext) >= best["floor"] and (ext > 0) == last.get("up", best["move"] > 0)
                    and (ext > 0) == (best["move"] > 0)):
                continue
        best.update({"value": v, "mark": u[c]["mark"], "vol24": u[c]["vol"], "kind": _kind(c),
                     "us_hours": _us_hours(now)})
        hits.append(best)
    # 15/12: one line per underlying (xyz:SNDK + io:SNDK = same move); keep the strongest
    by = {}
    for h in hits:
        u = _under(h["coin"])
        if u not in by or h["z"] > by[u]["z"]:
            by[u] = h
    return list(by.values())


def _context(h: Dict) -> Dict:
    q = _name(h["coin"])
    return {"query": q, "tweets": _x_search(q), "news": _news(q)}


def _message(hits: List[Dict]) -> str:
    from .integrations import _esc
    if len(hits) >= CLUSTER_N:
        down = sum(1 for h in hits if h["move"] < 0)
        lines = [f"⚡ <b>{len(hits)} markten bewegen tegelijk</b> ({down} omlaag, {len(hits) - down} omhoog) — "
                 f"waarschijnlijk één thema:"]
        for h in sorted(hits, key=lambda x: -x["z"])[:10]:
            lines.append(f"• {h['coin']} {h['move'] * 100:+.1f}% in {h['win_min']} min ({h['z']:.0f}× normaal), {_fmt_px(h['mark'])}")
        ctx = hits[0].get("ctx") or {}
    else:
        lines = []
        for h in hits:
            rel = " t.o.v. Nasdaq" if h["kind"] == "stock" else ""
            link = f"<a href=\"https://app.hyperliquid.xyz/trade/{h['coin']}\">{h['coin']}</a>"
            lines.append(f"⚡ <b>{link} {h['move'] * 100:+.1f}%</b>{rel} in {h['win_min']} min "
                         f"({h['z']:.0f}× normaal) · nu {_fmt_px(h['mark'])} · volume 24u ${h['vol24'] / 1e6:,.0f}M"
                         + (" · <i>buiten beursuren VS</i>" if h["kind"] == "stock" and not h["us_hours"] else ""))
        ctx = hits[0].get("ctx") or {}
    # 10/12 (Joris: "lange telegrams"): only tweets with real reach, max 2 short lines, 2 headlines.
    tw = [t for t in (ctx.get("tweets") or []) if (t.get("likes") or 0) >= 50][:2]
    for t in tw:
        lines.append(f"🐦 @{_esc(t['user'])} ({t.get('likes') or 0:,}♥, {_age(t.get('created'))}): {_esc(t['text'][:140])}")
    for n in (ctx.get("news") or [])[:2]:
        lines.append(f"📰 {_esc(n[:120])}")
    if not tw and not ctx.get("news"):
        lines.append("Geen oorzaak gevonden op X of in het nieuws.")
    return "\n".join(lines)


def _outcomes(u: Dict):
    """1h / 4h / 24h after each alert: move in the alert's direction (raw mark)."""
    rows = _read()
    done = {(r["alert_ts"], r["h"]) for r in rows if r.get("event") == "OUTCOME"}
    now = time.time()
    for r in rows:
        if r.get("event") != "ALERT" or r["coin"] not in u:
            continue
        age_h = (now - r["ts_epoch"]) / 3600
        for h in (1, 4, 24):
            if age_h >= h and age_h < h + 1 and (r["ts"], h) not in done:
                px = u[r["coin"]]["mark"]
                sign = 1 if r["move"] > 0 else -1
                _append({"event": "OUTCOME", "alert_ts": r["ts"], "coin": r["coin"], "h": h, "px": px,
                         "follow_pct": round(sign * (px / r["mark"] - 1) * 100, 2)})


async def run_cycle():
    global _sigma_ts
    u = await asyncio.to_thread(_universe)
    if not u:
        return
    if time.time() - _sigma_ts > 6 * 3600:
        await asyncio.to_thread(_refresh_sigma, list(u))
    hits = _scan(u)
    try:
        await asyncio.to_thread(_outcomes, u)
    except Exception as e:
        logger.warning(f"move_alert outcomes: {e}")
    if not hits:
        return
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    for h in hits:
        _last[_under(h["coin"])] = {"ts": time.time(), "values": {h["coin"]: h["value"]}, "up": h["move"] > 0}
    if _day.get(day, 0) >= MAX_PER_DAY and max(h["z"] for h in hits) < BYPASS_Z:
        for h in hits:
            _append({"event": "ALERT", "ts": datetime.now(timezone.utc).isoformat(), "ts_epoch": time.time(),
                     "coin": h["coin"], "move": round(h["move"], 4), "win_min": h["win_min"], "z": round(h["z"], 1),
                     "mark": h["mark"], "sent": False, "reason": "dagmaximum"})
        return
    _day[day] = _day.get(day, 0) + 1
    main = max(hits, key=lambda x: x["z"])
    main["ctx"] = await asyncio.to_thread(_context, main)
    hits = [main] + [h for h in hits if h is not main]
    msg = _message(hits)
    from .integrations import send_telegram
    sent = await send_telegram(msg, disable_web_page_preview=True)
    ts = datetime.now(timezone.utc).isoformat()
    for h in hits:
        _append({"event": "ALERT", "ts": ts, "ts_epoch": time.time(), "coin": h["coin"], "move": round(h["move"], 4),
                 "win_min": h["win_min"], "z": round(h["z"], 1), "mark": h["mark"], "kind": h["kind"],
                 "value": h["value"], "us_hours": h["us_hours"], "cluster": len(hits), "sent": bool(sent),
                 "ctx": h.get("ctx")})
    tw = (main.get("ctx") or {}).get("tweets") or []
    news = (main.get("ctx") or {}).get("news") or []
    text = (f"MOVE ALERT {main['coin']} {main['move'] * 100:+.1f}% in {main['win_min']} min "
            f"({main['z']:.0f}x normal{', relative to Nasdaq' if main['kind'] == 'stock' else ''}), mark {main['mark']}"
            + (f"; {len(hits)} markets at once: " + ", ".join(f"{h['coin']} {h['move'] * 100:+.1f}%" for h in hits[1:8]) if len(hits) > 1 else "")
            + ". Top X: " + " || ".join(f"@{t['user']} ({t.get('likes')} likes, {t.get('created')}): {t['text'][:200]}" for t in tw[:3])
            + ". News: " + " | ".join(news)
            + ". Find the cause. Unverified rumour still moving the market -> consider event_trader class rumor_move "
              "(paper) and close it with `close <id>` once it is confirmed or denied.")
    with TRIGGERS.open("a") as g:
        g.write(json.dumps({"ts": ts, "source": "move_alert", "pattern": "price_move", "text": text[:2500]}) + "\n")


def get_status(limit: int = 50) -> Dict:
    rows = _read()
    alerts = [r for r in rows if r.get("event") == "ALERT"][-limit:]
    outs = {}
    for r in rows:
        if r.get("event") == "OUTCOME":
            outs.setdefault(r["alert_ts"] + r["coin"], {})[r["h"]] = r["follow_pct"]
    for a in alerts:
        a["outcomes"] = outs.get(a["ts"] + a["coin"], {})
    return {"alerts": alerts[::-1], "tracked_markets": len(_hist), "with_sigma": len(_sigma)}
