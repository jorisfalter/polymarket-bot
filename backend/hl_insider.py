"""Hyperliquid insider-trade detector (alerts only, never trades).

Joris 2026-11-30: "melden via telegram, alle markten die je voorstelt". Same idea as the
Polymarket detector: a FRESH wallet that takes a LARGE, ONE-SIDED position in ONE market.
Hyperliquid's trade feed carries both wallet addresses, and a wallet's first deposit is
public, so all of this is observable.

Markets: every HIP-3 dex market (stocks, indices, commodities, pre-IPO: xyz, io, ...) plus
main-dex coins outside the majors (where pre-listing insiders would show up).

Signal (per wallet x market, rolling NET_WINDOW): |net taker+maker notional| >= max(MIN_USD,
OI_FRAC x open interest), then the wallet check: first deposit < FRESH_DAYS ago AND traded
<= MAX_COINS distinct coins in its recent fills, AND it still holds the position.
Outcome: price move in the flagged direction after 24h and 72h (journal + status).

Research context (docs/research/hyperliquid-insiders.md): following HL insiders was not
profitable; this lane is for detection/content first, its outcomes decide if it is more.
Journal: data/hl_insider.jsonl (append-only).
"""
from __future__ import annotations

import asyncio
import json
import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

import httpx
from loguru import logger

DATA = Path(__file__).resolve().parent.parent / "data"
JOURNAL = DATA / "hl_insider.jsonl"
MARKETS_STATE = DATA / "hl_insider_markets.json"
HL = "https://api.hyperliquid.xyz/info"
WS = "wss://api.hyperliquid.xyz/ws"

MIN_USD = 50_000
OI_FRAC = 0.01
NET_WINDOW_S = 6 * 3600
FRESH_DAYS = 7
MAX_COINS = 3
MAJOR_VOL_USD = 100e6          # main-dex coins above this daily volume are skipped (BTC, ETH...)
DEDUPE_S = 7 * 86400
REFRESH_MARKETS_S = 6 * 3600   # full reconnect
NEW_MARKETS_POLL_S = 15 * 60   # look for new listings and subscribe them on the live connection
NEW_MARKET_DAYS = 7
STALE_FEED_S = 15 * 60
FRESH_MONEY_H = 48            # Telegram only when money came in shortly before the bet
BIG_TRADES = DATA / "hl_big_trades.jsonl"
BIG_USD = 1_000_000            # one taker order (fills grouped by tx hash) this large is logged
BIG_USD_MAJOR = 5_000_000      # BTC/ETH/... have far more $1M orders; higher bar there
BIG_FLUSH_S = 5
MAX_ALERTS_PER_DAY = 15        # safety net against a bug flooding Telegram; real volume is ~2-3/day (Joris 2/12)
# 18/12 (Joris "actiever naar insider trades zoeken"): every HIP-3 trade with both wallets, so after a
# big move we can see who was positioned before it and find wallets that are early more than once.
TAPE_DIR = DATA / "hl_tape"
TAPE_FLUSH_S = 60
_tape: List[str] = []
_tape_flushed = [0.0]
SERVICE_MIN_DESTS = 50         # funder that sent to this many wallets = exchange/app, not a person

_state = {"last_msg": 0.0, "subs": 0, "started": 0.0, "candidates": 0, "flags": 0, "last_stale_alert": 0.0}
_markets: Dict[str, Dict] = {}            # coin -> {"oi_usd", "px", "dex"}
_flows: Dict[tuple, deque] = defaultdict(deque)   # (user, coin) -> deque[(t, signed_usd)]
_checked: Dict[tuple, float] = {}         # (user, coin) -> last wallet check time
_all_seen: set = set()                    # every market name the API ever listed (incl. dead/majors)
_new_markets: Dict[str, float] = {}       # market -> first seen (only markets born after startup)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _append(rec: Dict):
    DATA.mkdir(parents=True, exist_ok=True)
    with JOURNAL.open("a") as f:
        f.write(json.dumps(rec) + "\n")


def _read() -> List[Dict]:
    if not JOURNAL.exists():
        return []
    out = []
    for line in JOURNAL.read_text().splitlines():
        try:
            out.append(json.loads(line))
        except Exception:
            pass
    return out


async def _info(c: httpx.AsyncClient, body: Dict):
    r = await c.post(HL, json=body)
    r.raise_for_status()
    return r.json()


async def _load_markets(c: httpx.AsyncClient) -> Dict[str, Dict]:
    """All markets worth watching. A market that did not exist at an earlier load is NEW and is
    watched for NEW_MARKET_DAYS whatever its volume: a fresh listing is where an insider would
    show up first (Joris 2026-11-30). The first load only learns what exists."""
    out = {}
    if not _all_seen and MARKETS_STATE.exists():  # survive restarts: listings during downtime count as new
        try:
            s = json.loads(MARKETS_STATE.read_text())
            _all_seen.update(s.get("all_seen", []))
            _new_markets.update(s.get("new", {}))
        except Exception:
            pass
    first_load = not _all_seen
    dexs = [None] + [d["name"] for d in await _info(c, {"type": "perpDexs"}) if d]
    for d in dexs:
        try:
            meta, ctx = await _info(c, {"type": "metaAndAssetCtxs", **({"dex": d} if d else {})})
        except Exception:
            continue  # a failed dex is skipped this time; its markets are not marked new later
        for a, x in zip(meta["universe"], ctx):
            name = a["name"]
            if not first_load and name not in _all_seen:
                _new_markets[name] = time.time()
                logger.warning(f"hl_insider: NEW market {name}, watched regardless of volume")
            _all_seen.add(name)
            if a.get("isDelisted"):
                continue
            px = float(x.get("markPx") or 0)
            vol = float(x.get("dayNtlVlm") or 0)
            is_new = time.time() - _new_markets.get(name, 0) < NEW_MARKET_DAYS * 86400
            if not px:
                continue
            if d is None and vol > MAJOR_VOL_USD and not is_new:
                # majors (BTC, ETH...): no insider check, only the big-trade log (Joris 1/12)
                out[name] = {"oi_usd": float(x["openInterest"]) * px, "px": px, "dex": "", "new": False, "major": True}
                continue
            if vol < 10_000 and not is_new:  # dead market
                continue
            out[name] = {"oi_usd": float(x["openInterest"]) * px, "px": px, "dex": d or "", "new": is_new}
    try:
        MARKETS_STATE.write_text(json.dumps({"all_seen": sorted(_all_seen), "new": _new_markets}))
    except Exception:
        pass
    return out


def _acct_lev(rec: Dict) -> float:
    """24/12 HOOD: wallet bought $1.38M GOOGL a minute before $309k HOOD on $341k; position/account said 0.9x,
    the account was at 5x. Use all open positions on the dex (totalNtlPos) when logged."""
    return max(rec["position_usd"], rec.get("total_ntl") or 0) / max(rec.get("account_value") or 0, 1)


async def _wallet_check(c: httpx.AsyncClient, user: str, coin: str, net_usd: float) -> Optional[Dict]:
    """Fresh + concentrated + still holding? Returns the flag record or None."""
    ledger = await _info(c, {"type": "userNonFundingLedgerUpdates", "user": user, "startTime": 0})
    first = min((e["time"] for e in ledger), default=None)
    last_in = max((e["time"] for e in ledger), default=None)
    # realized PnL from other markets in the last 48h: a trader rolling winnings into the next
    # bet (2026-11-30 SNXX case) looks fresh+concentrated but is not "deposit, then bet"
    age_d = (time.time() * 1000 - first) / 86400_000 if first else None
    if age_d is None or age_d > FRESH_DAYS:
        return None
    fills = await _info(c, {"type": "userFills", "user": user})
    coins = {f["coin"] for f in fills}
    if len(coins) > MAX_COINS:
        return None
    dex = _markets.get(coin, {}).get("dex", "")
    st = await _info(c, {"type": "clearinghouseState", "user": user, **({"dex": dex} if dex else {})})
    pos = next((float(p["position"]["szi"]) for p in st["assetPositions"] if p["position"]["coin"] == coin), 0.0)
    if pos == 0 or (pos > 0) != (net_usd > 0):
        return None
    m = _markets[coin]
    pos_usd = abs(pos) * m["px"]
    cf = [f for f in fills if f["coin"] == coin]
    exec_ = {"fills": len(cf), "maker_pct": round(100 * sum(not f.get("crossed", True) for f in cf) / len(cf)) if cf else None}
    try:
        hedge = await _hedge(c, user, coin, pos, pos_usd, coins, dex, st)
    except Exception as e:
        logger.debug(f"hl_insider: hedge lookup failed: {e}")
        hedge = None
    deposits = sum(float(e["delta"].get("usdc") or e["delta"].get("usdcValue") or e["delta"].get("amount") or 0)
                   for e in ledger if e["delta"].get("type") in ("deposit", "send", "spotTransfer", "accountClassTransfer")
                   and e["delta"].get("destination", user).lower() == user.lower())
    now_ms = time.time() * 1000
    rolled = sum(float(f.get("closedPnl", 0)) for f in fills if f["coin"] != coin and f["time"] > now_ms - 48 * 3600_000)
    hrs_dep = round((now_ms - last_in) / 3600_000, 1) if last_in else None
    fresh_money = hrs_dep is not None and hrs_dep <= FRESH_MONEY_H
    try:
        funder = await _funder(c, user, ledger)
    except Exception as e:
        logger.debug(f"hl_insider: funder lookup failed: {e}")
        funder = None
    return {"event": "FLAG", "ts": _now_iso(), "t_ms": int(time.time() * 1000), "user": user, "coin": coin,
            "funder": funder, "new_market": bool(m.get("new")),
            "hours_since_last_deposit": hrs_dep, "rolled_pnl_48h": round(rolled),
            "pattern": "deposit_then_bet" if fresh_money else "rolling_winnings",
            "side": "long" if pos > 0 else "short", "position_usd": round(pos_usd),
            "net_6h_usd": round(net_usd), "pct_of_oi": round(pos_usd / m["oi_usd"] * 100, 1) if m["oi_usd"] else None,
            "wallet_age_days": round(age_d, 1), "coins_traded": sorted(coins), "deposits_usd": round(deposits),
            "px": m["px"], "account_value": float(st["marginSummary"]["accountValue"]), "hedge": hedge,
            "total_ntl": round(float(st["marginSummary"].get("totalNtlPos") or 0)), "exec": exec_}


# 18/12 (Joris "een expertise / confidence score"): conviction score 0-8 shown on Telegram.
# Leverage: gamblers sit at 10-20x, conviction at <= 3x. Size. Cluster: other fresh wallets on the same
# market + side within 48h (EWY 12-14/12: three wallets, ~$1M each, 0.6-2x -> -14.5%).
# Backtest on the 136 flags 30/11-15/12 (72h, in the wallet's direction; picked after seeing EWY, so
# not proof): score 0-3 n=121 +0.8%, 50% right; score >= 4 n=15 +3.9%, 80% right.
# Execution (split order / maker share) is logged and shown but not scored until it is tested.
def _confidence(rec: Dict, journal: List[Dict]) -> Dict:
    lev = _acct_lev(rec)
    t = datetime.fromisoformat(rec["ts"]).timestamp()
    others = {r["user"]: r["position_usd"] for r in journal
              if r.get("event") == "FLAG" and r["coin"] == rec["coin"] and r["side"] == rec["side"]
              and r["user"] != rec["user"] and 0 <= t - datetime.fromisoformat(r["ts"]).timestamp() < 48 * 3600}
    p_lev = 3 if lev <= 1.5 else 2 if lev <= 3 else 1 if lev <= 5 else 0 if lev <= 10 else -2
    p_size = 2 if rec["position_usd"] >= 1e6 else 1 if rec["position_usd"] >= 250e3 else 0
    p_cl = 3 if len(others) >= 2 else 2 if others else 0
    return {"score": max(0, p_lev + p_size + p_cl), "lev": round(lev, 1), "p_lev": p_lev, "p_size": p_size,
            "p_cluster": p_cl, "cluster_wallets": len(others) + 1 if others else 0,
            "cluster_usd": round(sum(others.values()) + rec["position_usd"]) if others else 0}


def _conf_lines(rec: Dict) -> str:
    c = rec.get("confidence")
    if not c:
        return ""
    lev = c["lev"]
    lev_lbl = ("lage hefboom = overtuiging" if lev <= 3 else "middelmatige hefboom" if lev <= 10
               else "hoge hefboom = gokker")
    out = ""
    if c["cluster_wallets"]:
        out += (f"🔁 <b>{c['cluster_wallets']}e verse wallet in 48u</b> die {rec['side'].upper()} gaat op deze markt "
                f"(samen ${c['cluster_usd']:,})\n")
    ex = rec.get("exec") or {}
    exe = ""
    if ex.get("fills"):
        exe = f"; uitvoering {ex['fills']} fills, {ex['maker_pct']}% limietorders"
    lvl = "hoog" if c["score"] >= 5 else "middel" if c["score"] >= 3 else "laag"
    out += (f"🎯 Overtuigingsscore <b>{c['score']}/8 ({lvl})</b>: hefboom {lev}× ({lev_lbl}), "
            f"positie ${rec['position_usd']:,}{exe}\n")
    return out


# 16/12 xyz:SKHY: a fresh wallet "short $668k" was also long $709k xyz:SKHX (the other SK Hynix
# listing) = a spread trade between two listings, no view on the stock. Opposite positions on
# other non-macro markets worth >= HEDGE_MIN of the flagged one -> pair trade, no Telegram.
# Index/FX legs (MACRO) don't count: shorting XYZ100 against a single stock is a beta hedge,
# the single-stock bet can still be inside information.
HEDGE_MIN = 0.5


async def _hedge(c, user, coin, pos, pos_usd, coins, dex, st) -> Optional[Dict]:
    states = {dex: st}
    for other in coins:
        d = _markets.get(other, {}).get("dex", "")
        if d not in states:
            states[d] = await _info(c, {"type": "clearinghouseState", "user": user, **({"dex": d} if d else {})})
    legs = []
    for s in states.values():
        for p in s["assetPositions"]:
            q = p["position"]
            oc, szi = q["coin"], float(q["szi"])
            if oc == coin or szi == 0 or (szi > 0) == (pos > 0) or oc.split(":", 1)[-1] in MACRO:
                continue
            legs.append((oc, abs(float(q["positionValue"]))))
    usd = sum(v for _, v in legs)
    if not legs:
        return None
    return {"coins": [l[0] for l in legs], "usd": round(usd), "ratio": round(usd / max(pos_usd, 1), 2)}


async def _funder(c: httpx.AsyncClient, user: str, ledger: List[Dict]) -> Optional[Dict]:
    """Where did the money come from? An internal Hyperliquid 'send' from an existing account
    (2026-11-30 xyz:ANT case: a 25-day-old ETH whale sent $6M to a brand-new wallet 4 minutes
    before a $5M short) means the 'fresh wallet' is a side wallet of a known trader."""
    sends = [e["delta"] for e in ledger if e["delta"].get("type") == "send"
             and (e["delta"].get("destination") or "").lower() == user.lower() and e["delta"].get("user")]
    if not sends:
        kinds = sorted({e["delta"].get("type") for e in ledger})
        return {"source": "external", "ledger_types": kinds}
    amt = defaultdict(float)
    for d in sends:
        amt[d["user"].lower()] += float(d.get("usdcValue") or d.get("amount") or 0)
    src = max(amt, key=amt.get)
    led = await _info(c, {"type": "userNonFundingLedgerUpdates", "user": src, "startTime": 0})
    first = min((e["time"] for e in led), default=None)
    # 2026-11-30 io:MU case: the "funder" sent to 14,366 wallets = an exchange/app hot wallet;
    # says nothing about who the trader is. One ledger page is enough to see that pattern.
    dests = {(e["delta"].get("destination") or "").lower() for e in led
             if (e["delta"].get("user") or "").lower() == src and e["delta"].get("destination")}
    if len(dests) >= SERVICE_MIN_DESTS:
        return {"source": "service", "address": src, "sent_usd": round(amt[src]),
                "distinct_recipients_seen": len(dests),
                "age_days": round((time.time() * 1000 - first) / 86400_000, 1) if first else None}
    st = await _info(c, {"type": "clearinghouseState", "user": src})
    fills = await _info(c, {"type": "userFills", "user": src})
    vol = defaultdict(float)
    for f in fills:
        vol[f["coin"]] += float(f["px"]) * float(f["sz"])
    positions = [{"coin": p["position"]["coin"], "usd": round(float(p["position"]["positionValue"])),
                  "side": "long" if float(p["position"]["szi"]) > 0 else "short"} for p in st["assetPositions"]]
    return {"source": "hyperliquid_wallet", "address": src, "sent_usd": round(amt[src]),
            "age_days": round((time.time() * 1000 - first) / 86400_000, 1) if first else None,
            "account_value": round(float(st["marginSummary"]["accountValue"])),
            "top_coins": [k for k, _ in sorted(vol.items(), key=lambda kv: -kv[1])[:5]],
            "positions": positions[:5]}


def _funder_line(f: Optional[Dict]) -> str:
    from .integrations import _esc
    if not f:
        return ""
    if f.get("source") == "service":
        return (f"🏦 Geld via een <b>dienst/app</b> "
                f"<a href=\"https://hypurrscan.io/address/{f['address']}\">{f['address'][:8]}…</a> "
                f"(stuurt naar {f['distinct_recipients_seen']}+ wallets): bron niet herleidbaar\n")
    if f.get("source") != "hyperliquid_wallet":
        return "Geld van buiten Hyperliquid (bridge/beurs)\n"
    pos = ", ".join(f"{p['side']} {p['coin']} ${p['usd']:,}" for p in f.get("positions", [])) or "geen open posities"
    return (f"💰 Geld van een <b>bestaande HL-wallet</b> "
            f"<a href=\"https://hypurrscan.io/address/{f['address']}\">{f['address'][:8]}…</a>: "
            f"{f['age_days']} dagen oud, account ${f['account_value']:,}, "
            f"handelde vooral {_esc(', '.join(f.get('top_coins') or ['niets']))}; nu: {_esc(pos)}\n")


# Macro markets (FX, indexes, rates, commodities, sector/country ETFs, crypto aggregates): far too
# big for one player and no company-specific secret to know. Journal + page only, no Telegram.
# Joris 2026-12-02 on two xyz:EUR alerts: "lijkt me niet echt manipuleerbaar".
MACRO = {"JPY", "EUR", "GBP", "XYZ100", "SP500", "KR200", "JP225", "NIFTY", "EWY", "EWJ", "EWZ", "EWT",
         "SMH", "SOXL", "SOXS", "TQQQ", "MAGS", "XLE", "XBI", "TLT", "KORU", "IGV", "GDX", "URNM",
         "10Y", "30Y", "2Y", "TOTAL2", "OTHERS", "BTCD", "BVIV", "GOLD", "SILVER", "CL", "BRENTOIL",
         "COPPER", "NATGAS", "PLATINUM", "PALLADIUM", "HO"}


def _telegram_worthy(coin: str) -> bool:
    return ":" in coin and coin.split(":", 1)[1] not in MACRO


MIN_TG_DEPOSIT = 50_000
MAX_TG_LEVERAGE = 5
# Joris 7/12 ("ok doen"): the $5.1M ANT short (10x) was filtered out. >= $1M on a HIP-3 market
# (stocks, pre-IPO, and also macro) always goes out; main-dex crypto stays journal-only.
HUGE_TG_USD = 1_000_000

_name_cache: Dict[str, Optional[str]] = {}
SENTINEL_TRIGGERS = DATA / "sentinel_triggers.jsonl"


async def _news(coin: str) -> List[str]:
    """Company name via Yahoo search, then up to 3 Google News headlines of the last 24h.
    Joris 2026-12-03: the NET long came 13h after the NSA post-quantum advisory and was judged a
    gamble because nobody checked the news."""
    import re, html
    tk = coin.split(":", 1)[-1]
    try:
        async with httpx.AsyncClient(timeout=8, headers={"User-Agent": "Mozilla/5.0"}) as c:
            from .move_alert import QUERY   # 12/12: xyz:CL (WTI) got Colgate headlines via the Yahoo ticker lookup
            if tk in QUERY:
                t = (await c.get("https://news.google.com/rss/search", params={
                    "q": f"{QUERY[tk]} when:1d", "hl": "en-US", "gl": "US", "ceid": "US:en"})).text
                heads = [html.unescape(h) for h in re.findall(r"<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", t)
                         if "Google News" not in h][:3]
                return [tk] + heads
            if tk not in _name_cache:
                r = await c.get("https://query1.finance.yahoo.com/v1/finance/search",
                                params={"q": tk, "quotesCount": 1, "newsCount": 0})
                q = (r.json().get("quotes") or [{}])[0]
                _name_cache[tk] = (q.get("shortname") or q.get("longname")) if q.get("symbol") == tk else None
            name = _name_cache[tk]
            if not name:
                return []
            short = re.sub(r",? (Inc\.?|Corp\.?|Corporation|Ltd\.?|plc|N\.V\.|Holdings?|Co\.)$", "", name).strip()
            t = (await c.get("https://news.google.com/rss/search", params={
                "q": f'"{short}" when:1d', "hl": "en-US", "gl": "US", "ceid": "US:en"})).text
            heads = [html.unescape(h) for h in re.findall(r"<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", t)
                     if "Google News" not in h][:3]
            return [f"{short}"] + heads
    except Exception as e:
        logger.debug(f"hl_insider news {coin}: {e}")
        return []


def _trigger_sentinel(rec: Dict, heads: List[str]):
    try:
        with SENTINEL_TRIGGERS.open("a") as f:
            f.write(json.dumps({"ts": rec["ts"], "source": "hyperliquid", "pattern": rec["pattern"],
                                "text": f"Hyperliquid fresh wallet {rec['side']} {rec['coin']} ${rec['position_usd']:,}, "
                                        f"wallet {rec['wallet_age_days']}d, deposited ${rec['deposits_usd']:,}. "
                                        f"Headlines: {' | '.join(heads)}"}) + "\n")
    except Exception as e:
        logger.warning(f"hl_insider: sentinel trigger failed: {e}")


async def _alert(rec: Dict):
    # Main-dex crypto (ADA, XTEN, ...): journal + page only. Joris 2026-12-01: real inside
    # information on crypto is very rare; the HIP-3 stock/index/pre-IPO markets are the point.
    huge = rec["position_usd"] >= HUGE_TG_USD and ":" in rec["coin"]  # HIP-3 only
    if not huge and not _telegram_worthy(rec["coin"]):
        return
    # Joris 5/12 "te veel kaf": 18 Telegrams in 3 days, none looked like inside information.
    # Lesson BE/PANW/AMD: small deposit + 8-10x leverage = gambler. Telegram only for a deposit
    # >= $50k at <= 5x (position / account value); the rest stays in the journal + Friday summary.
    if (rec.get("hedge") or {}).get("ratio", 0) >= HEDGE_MIN:
        return  # pair/spread trade: journal + page only
    lev = _acct_lev(rec)
    if not huge and (rec.get("deposits_usd", 0) < MIN_TG_DEPOSIT or lev > MAX_TG_LEVERAGE):
        return
    today = rec["ts"][:10]
    # count only flags that could have gone out: crypto/macro flags used to eat the cap
    # (2/12: 8 unsent EUR/JPY/ADA/... flags blocked the SNDK $537k alert)
    if sum(1 for r in _read() if r.get("event") == "FLAG" and r.get("pattern") == "deposit_then_bet"
           and r["ts"][:10] == today and _telegram_worthy(r["coin"])) > MAX_ALERTS_PER_DAY:
        return
    # one Telegram per wallet per 24h: 2/12 evening one $5M wallet shorting an AI-stock basket
    # (AAOI, BB, IREN, NBIS, PURRDAT) sent five separate alerts. Later coins stay in the journal.
    rows = _read()
    sent = {r["flag_ts"] for r in rows if r.get("event") == "SENT"}
    cutoff = datetime.fromisoformat(rec["ts"]).timestamp() - 86400
    if any(r.get("event") == "FLAG" and r.get("user") == rec["user"] and r["ts"] in sent
           and datetime.fromisoformat(r["ts"]).timestamp() > cutoff for r in rows):
        return
    try:
        from .integrations import send_telegram, _esc
        coin = rec["coin"]
        new = "🆕 <b>Nieuwe markt</b> (minder dan 7 dagen genoteerd)\n" if rec.get("new_market") else ""
        heads = await _news(coin)
        # Joris 4/12 (AMD): three headlines looked like "there is news"; they are just the latest
        # Google News hits for the name. Label them as context; the sentinel judges the link and
        # only sends its own Telegram when the news explains the trade.
        news = (f"📰 <i>Laatste koppen over {_esc(heads[0])} (automatisch, 24u; geen oordeel)</i>:\n"
                + "".join(f"• {_esc(h[:120])}\n" for h in heads[1:])
                + "🔎 Sentinel checkt het verband; alleen een bericht als het nieuws de trade verklaart.\n"
                if len(heads) > 1 else "📰 geen nieuws gevonden (24u)\n")
        msg = (f"🕵️ <b>Hyperliquid: verse wallet, grote positie</b>\n{new}"
               f"<b>{_esc(coin)}</b> {rec['side'].upper()} ${rec['position_usd']:,} "
               f"({rec['pct_of_oi']}% van open interest) @ {rec['px']}\n"
               f"Wallet {rec['wallet_age_days']} dagen oud, handelde enkel: {_esc(', '.join(rec['coins_traded']))}\n"
               f"Gestort ~${rec['deposits_usd']:,}, laatste storting {rec['hours_since_last_deposit']}u voor de trade\n"
               f"{_funder_line(rec.get('funder'))}"
               f"{_conf_lines(rec)}"
               f"{news}"
               f"<a href=\"https://app.hyperliquid.xyz/trade/{coin}\">markt</a> · "
               f"<a href=\"https://hypurrscan.io/address/{rec['user']}\">wallet</a>\n"
               f"<i>Alleen detectie; uitkomst na 24u/72u volgt in het dashboard.</i>")
        await send_telegram(msg, disable_web_page_preview=True)
        _append({"event": "SENT", "ts": _now_iso(), "flag_ts": rec["ts"]})
        _trigger_sentinel(rec, heads)
    except Exception as e:
        logger.warning(f"hl_insider: telegram failed: {e}")


def _recent_flag(user: str, coin: str, journal: List[Dict]) -> bool:
    cutoff = (time.time() - DEDUPE_S) * 1000
    return any(r.get("event") == "FLAG" and r["user"] == user and r["coin"] == coin and r["t_ms"] > cutoff
               for r in journal)


_big: Dict[str, Dict] = {}


def _track_big(t: Dict, usd: float, now: float):
    """Group fills of one taker order (same tx hash) and log the order if it is big."""
    h = t.get("hash") or ""
    key = f"{t['coin']}|{h}" if h and h.strip("0x") else f"{t['coin']}|tid{t.get('tid')}"
    b = _big.get(key)
    if not b:
        buyer, seller = t["users"]
        b = _big[key] = {"t": now, "time_ms": t.get("time"), "coin": t["coin"], "hash": h,
                         "side": "buy" if t.get("side") == "B" else "sell",
                         "taker": buyer if t.get("side") == "B" else seller,
                         "usd": 0.0, "sz": 0.0, "px_first": float(t["px"]), "px_last": float(t["px"]), "fills": 0}
    b["usd"] += usd
    b["sz"] += float(t["sz"])
    b["px_last"] = float(t["px"])
    b["fills"] += 1


def _flush_big(now: float, force: bool = False):
    for k in [k for k, b in _big.items() if force or now - b["t"] > BIG_FLUSH_S]:
        b = _big.pop(k)
        thr = BIG_USD_MAJOR if _markets.get(b["coin"], {}).get("major") else BIG_USD
        if b["usd"] < thr:
            continue
        rec = {"ts": _now_iso(), **{k2: v for k2, v in b.items() if k2 != "t"}}
        rec["usd"] = round(b["usd"])
        rec["avg_px"] = b["usd"] / b["sz"] if b["sz"] else None
        rec["slippage_pct"] = round((b["px_last"] / b["px_first"] - 1) * 100, 3)
        try:
            BIG_TRADES.parent.mkdir(parents=True, exist_ok=True)
            with BIG_TRADES.open("a") as f:
                f.write(json.dumps(rec) + "\n")
        except Exception as e:
            logger.debug(f"hl_insider: big-trade log failed: {e}")


def get_big_trades(hours: float = 24, limit: int = 50) -> List[Dict]:
    if not BIG_TRADES.exists():
        return []
    since = time.time() * 1000 - hours * 3600 * 1000
    rows = []
    for line in BIG_TRADES.read_text().splitlines():
        try:
            r = json.loads(line)
        except Exception:
            continue
        if (r.get("time_ms") or 0) >= since:
            rows.append(r)
    return sorted(rows, key=lambda r: -r["usd"])[:limit]


async def _on_trades(c: httpx.AsyncClient, trades: List[Dict]):
    now = time.time()
    hits = []
    for t in trades:
        coin = t["coin"]
        if coin not in _markets:
            continue
        usd = float(t["px"]) * float(t["sz"])
        _track_big(t, usd, now)
        if ":" in coin:
            _tape.append(json.dumps({"t": t["time"], "c": coin, "px": t["px"], "sz": t["sz"], "s": t["side"],
                                     "b": t["users"][0], "x": t["users"][1]}, separators=(",", ":")))
        if _markets[coin].get("major"):
            continue
        buyer, seller = t["users"]
        for user, sign in ((buyer, 1), (seller, -1)):
            dq = _flows[(user, coin)]
            dq.append((now, sign * usd))
            while dq and dq[0][0] < now - NET_WINDOW_S:
                dq.popleft()
            net = sum(x[1] for x in dq)
            thr = max(MIN_USD, OI_FRAC * _markets[coin]["oi_usd"])
            if abs(net) >= thr and now - _checked.get((user, coin), 0) > 3600:
                _checked[(user, coin)] = now
                hits.append((user, coin, net))
    if not hits:
        return
    journal = _read()
    for user, coin, net in hits:
        _state["candidates"] += 1
        if _recent_flag(user, coin, journal):
            continue
        try:
            rec = await _wallet_check(c, user, coin, net)
        except Exception as e:
            logger.debug(f"hl_insider: wallet check {user[:10]} failed: {e}")
            continue
        if rec:
            _state["flags"] += 1
            try:
                rec["confidence"] = _confidence(rec, journal)
            except Exception as e:
                logger.debug(f"hl_insider: confidence failed: {e}")
            _append(rec)
            journal.append(rec)
            logger.warning(f"hl_insider FLAG {coin} {rec['side']} ${rec['position_usd']:,} wallet {rec['wallet_age_days']}d")
            if rec["pattern"] == "deposit_then_bet":
                await _alert(rec)  # rolling_winnings: journal + outcomes only, no Telegram


def _flush_tape(force: bool = False):
    if not _tape or (not force and time.time() - _tape_flushed[0] < TAPE_FLUSH_S):
        return
    import gzip
    try:
        TAPE_DIR.mkdir(exist_ok=True)
        day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        with gzip.open(TAPE_DIR / f"{day}.jsonl.gz", "at") as f:
            f.write("\n".join(_tape) + "\n")
    except Exception as e:
        logger.warning(f"hl_insider: tape write failed: {e}")
    _tape.clear()
    _tape_flushed[0] = time.time()


def _prune():
    now = time.time()
    for k in [k for k, dq in _flows.items() if not dq or dq[-1][0] < now - NET_WINDOW_S]:
        del _flows[k]
    for k in [k for k, t in _checked.items() if t < now - 86400]:
        del _checked[k]


async def run_forever():
    """Background task started from the app lifespan. Reconnects forever."""
    import websockets
    _state["started"] = time.time()
    async with httpx.AsyncClient(timeout=15) as c:
        while True:
            try:
                _markets.clear()
                _markets.update(await _load_markets(c))
                loaded = time.time()
                async with websockets.connect(WS, ping_interval=None, max_size=2 ** 23) as ws:
                    for coin in _markets:
                        await ws.send(json.dumps({"method": "subscribe", "subscription": {"type": "trades", "coin": coin}}))
                    _state["subs"] = len(_markets)
                    logger.info(f"hl_insider: watching {len(_markets)} markets")
                    last_ping = time.time()
                    polled = time.time()
                    while time.time() - loaded < REFRESH_MARKETS_S:
                        if time.time() - polled > NEW_MARKETS_POLL_S:
                            polled = time.time()
                            try:
                                fresh = await _load_markets(c)
                            except Exception as e:
                                logger.debug(f"hl_insider: market poll failed: {e}")
                                fresh = {}
                            added = [k for k in fresh if k not in _markets]
                            for coin in added:
                                await ws.send(json.dumps({"method": "subscribe", "subscription": {"type": "trades", "coin": coin}}))
                            for k, v in fresh.items():  # also refreshes OI/price for the thresholds
                                _markets[k] = v
                            _state["subs"] = len(_markets)
                            if added:
                                logger.warning(f"hl_insider: now also watching {added}")
                        if time.time() - last_ping > 30:
                            await ws.send(json.dumps({"method": "ping"}))
                            last_ping = time.time()
                        try:
                            raw = await asyncio.wait_for(ws.recv(), timeout=35)
                        except asyncio.TimeoutError:
                            continue
                        _state["last_msg"] = time.time()
                        msg = json.loads(raw)
                        if msg.get("channel") == "trades":
                            await _on_trades(c, msg["data"])
                        _flush_big(time.time())
                        _flush_tape()
                        if len(_flows) > 200_000:
                            _prune()
                    _prune()
            except asyncio.CancelledError:
                raise
            except Exception as e:
                logger.warning(f"hl_insider: stream error {e}; reconnect in 30s")
                await asyncio.sleep(30)


FOLLOW_DAYS = 7
SENT_TRACKING_FROM_MS = 1796230000000  # 2026-12-02 ~16:47 UTC
GROW_FACTOR = 2.0


async def _follow_up(c: httpx.AsyncClient, j: List[Dict]):
    """Telegram-flagged wallets: report when the position doubles (or doubles again) and when it
    is closed, with the realized result. Joris 2026-11-30: "ik wil dit soort info niet missen"
    (the ANT short went from $5M to $10M within an hour of the flag)."""
    cutoff = (time.time() - FOLLOW_DAYS * 86400) * 1000
    sent = {r["flag_ts"] for r in j if r.get("event") == "SENT"}
    for f in [r for r in j if r.get("event") == "FLAG" and r.get("pattern") == "deposit_then_bet"
              and r["t_ms"] > cutoff and _telegram_worthy(r["coin"])]:  # main-dex crypto: no Telegram (see _alert)
        # only wallets whose flag actually reached Telegram (2/12: a "closed" message came for an
        # SNDK flag that the daily cap had held back); flags before this change keep the old rule
        if f["t_ms"] > SENT_TRACKING_FROM_MS and f["ts"] not in sent:
            continue
        fol = [r for r in j if r.get("event") == "FOLLOW" and r["flag_ts"] == f["ts"]]
        if any(r["kind"] == "closed" for r in fol):
            continue
        base = max([f["position_usd"]] + [r["position_usd"] for r in fol if r["kind"] == "grow"])
        dex = f["coin"].split(":")[0] if ":" in f["coin"] else ""
        st = await _info(c, {"type": "clearinghouseState", "user": f["user"], **({"dex": dex} if dex else {})})
        p = next((x["position"] for x in st["assetPositions"] if x["position"]["coin"] == f["coin"]), None)
        szi = float(p["szi"]) if p else 0.0
        same_side = szi != 0 and (szi > 0) == (f["side"] == "long")
        link = (f"<a href=\"https://app.hyperliquid.xyz/trade/{f['coin']}\">markt</a> · "
                f"<a href=\"https://hypurrscan.io/address/{f['user']}\">wallet</a>")
        if same_side:
            usd = round(float(p["positionValue"]))
            if usd < base * GROW_FACTOR:
                continue
            rec = {"event": "FOLLOW", "kind": "grow", "ts": _now_iso(), "flag_ts": f["ts"], "coin": f["coin"],
                   "user": f["user"], "position_usd": usd, "entry_px": float(p["entryPx"]),
                   "unrealized_pnl": round(float(p["unrealizedPnl"]))}
            msg = (f"📈 <b>Gemelde wallet bouwt bij</b>: {f['coin']} {f['side'].upper()} nu ${usd:,} "
                   f"(was ${base:,}), gem. instap {rec['entry_px']}, ongerealiseerd ${rec['unrealized_pnl']:,}\n{link}")
        else:
            fills = await _info(c, {"type": "userFillsByTime", "user": f["user"],
                                    "startTime": f["t_ms"] - NET_WINDOW_S * 1000})
            pnl = sum(float(x.get("closedPnl", 0)) - float(x.get("fee", 0)) for x in fills if x["coin"] == f["coin"])
            rec = {"event": "FOLLOW", "kind": "closed", "ts": _now_iso(), "flag_ts": f["ts"], "coin": f["coin"],
                   "user": f["user"], "position_usd": 0, "realized_pnl": round(pnl),
                   "flipped": szi != 0}
            hours = round((time.time() * 1000 - f["t_ms"]) / 3600_000, 1)
            msg = (f"🏁 <b>Gemelde wallet heeft gesloten</b>: {f['coin']} {f['side'].upper()} na {hours}u, "
                   f"gerealiseerd ${rec['realized_pnl']:,}{' (nu omgedraaid)' if rec['flipped'] else ''}\n{link}")
        _append(rec)
        j.append(rec)
        try:
            from .integrations import send_telegram
            await send_telegram(msg, disable_web_page_preview=True)
        except Exception as e:
            logger.warning(f"hl_insider: telegram failed: {e}")


async def check_outcomes_and_health():
    """Scheduler job (every 30 min): 24h/72h outcomes; alert once a day if the feed is dead."""
    now = time.time()
    if _state["started"] and now - _state["started"] > STALE_FEED_S and now - _state["last_msg"] > STALE_FEED_S \
            and now - _state["last_stale_alert"] > 86400:
        _state["last_stale_alert"] = now
        logger.error("hl_insider: trade feed silent for >15 min")
        try:
            from .integrations import send_telegram
            await send_telegram("⚠️ Hyperliquid insider-detector: trade-feed al >15 min stil (check logs).")
        except Exception:
            pass
    j = _read()
    try:
        async with httpx.AsyncClient(timeout=15) as c:
            await _follow_up(c, j)
    except Exception as e:
        logger.warning(f"hl_insider: follow-up failed: {e}")
    done = {(r["flag_ts"], r["horizon_h"]) for r in j if r.get("event") == "OUTCOME"}
    due = [(r, h) for r in j if r.get("event") == "FLAG" for h in (24, 72)
           if (r["ts"], h) not in done and now * 1000 >= r["t_ms"] + h * 3600_000]
    if not due:
        return
    async with httpx.AsyncClient(timeout=15) as c:
        mids = {}
        for dex in {(_markets.get(r["coin"], {}) or {}).get("dex", r["coin"].split(":")[0] if ":" in r["coin"] else "")
                    for r, _ in due}:
            try:
                mids.update(await _info(c, {"type": "allMids", **({"dex": dex} if dex else {})}))
            except Exception:
                pass
        for r, h in due:
            px = float(mids.get(r["coin"]) or 0)
            if not px:
                continue
            move = (px / r["px"] - 1) * 100 * (1 if r["side"] == "long" else -1)
            _append({"event": "OUTCOME", "ts": _now_iso(), "flag_ts": r["ts"], "coin": r["coin"], "user": r["user"],
                     "horizon_h": h, "px": px, "move_in_flag_direction_pct": round(move, 2),
                     "pattern": r.get("pattern", "deposit_then_bet")})


def weekly_lines() -> List[str]:
    """Lessons block for the Friday summary: did the flags go the right way, who lost it all,
    which funders keep showing up (Joris 2/12: "leren we iets van de failures?")."""
    j = _read()
    since = (time.time() - 7 * 86400) * 1000
    flags = [r for r in j if r.get("event") == "FLAG" and r.get("t_ms", 0) >= since]
    if not flags:
        return []
    ts = {r["ts"] for r in flags}
    o24 = [r["move_in_flag_direction_pct"] for r in j if r.get("event") == "OUTCOME" and r["flag_ts"] in ts and r["horizon_h"] == 24]
    closed = [r for r in j if r.get("event") == "FOLLOW" and r["kind"] == "closed" and r["flag_ts"] in ts]
    funders: Dict[str, int] = defaultdict(int)
    for r in flags:
        a = (r.get("funder") or {}).get("address")
        if a:
            funders[a[:6]] += 1
    top = sorted(funders.items(), key=lambda x: -x[1])[:2]
    lines = [f"{len(flags)} vlaggen ({sum(1 for r in flags if _telegram_worthy(r['coin']))} Telegram-waardig)"]
    if o24:
        lines.append(f"Na 24u de goede kant op: {sum(1 for v in o24 if v > 0)}/{len(o24)}, gem. {sum(o24) / len(o24):+.1f}%")
    if closed:
        lines.append(f"Gesloten: {len(closed)}, waarvan {sum(1 for r in closed if (r.get('realized_pnl') or 0) < 0)} met verlies "
                     f"(totaal ${sum(r.get('realized_pnl') or 0 for r in closed):+,.0f})")
    if top:
        lines.append("Meeste geld via: " + ", ".join(f"{a}… ({n}x)" for a, n in top))
    return lines


def get_status() -> Dict:
    j = _read()
    flags = [r for r in j if r.get("event") == "FLAG"]
    outs = [r for r in j if r.get("event") == "OUTCOME"]
    def summ(h, pattern=None):
        x = [r["move_in_flag_direction_pct"] for r in outs if r["horizon_h"] == h
             and (pattern is None or r.get("pattern", "deposit_then_bet") == pattern)]
        return {"n": len(x), "mean_pct": round(sum(x) / len(x), 2) if x else None,
                "right_direction": sum(1 for v in x if v > 0)}
    return {"feed": {"markets": _state["subs"], "seconds_since_last_msg": round(time.time() - _state["last_msg"]) if _state["last_msg"] else None,
                     "candidates_since_start": _state["candidates"], "flags_since_start": _state["flags"]},
            "n_flags": len(flags), "outcome_24h": summ(24), "outcome_72h": summ(72),
            "by_pattern": {p: {"24h": summ(24, p), "72h": summ(72, p)} for p in ("deposit_then_bet", "rolling_winnings")},
            "flags": flags[-30:][::-1], "outcomes": outs[-30:][::-1],
            "follows": [r for r in j if r.get("event") == "FOLLOW"][-50:][::-1]}


# --- Silent watch of interesting wallets (no Telegram) -------------------------------------
# Joris 2026-12-02: follow the SNDK/NVDA momentum trader for a week (first "a month", then "een week
# is voldoende"), then ping him on Telegram with whether he kept winning.
WATCH = {"0x6a1295aefd8176fd6fcc7b3520afa6855e7f16f0": "momentum trader SNDK/NVDA/GOOGL, flagged 2/12"}
WATCH_LOG = DATA / "hl_watch.jsonl"
WATCH_UNTIL = "2026-12-09"   # last snapshot date; watch_report() runs 2026-12-09 09:00 UTC


async def watch_snapshot():
    """Daily: all-time PnL, account value and open positions (all dexes) per watched wallet."""
    if _now_iso()[:10] > WATCH_UNTIL:
        return
    async with httpx.AsyncClient(timeout=20) as c:
        dexs = [None] + [d["name"] for d in await _info(c, {"type": "perpDexs"}) if d]
        for user, note in WATCH.items():
            try:
                pf = dict(await _info(c, {"type": "portfolio", "user": user}))["allTime"]
                pos, acct = [], 0.0
                for d in dexs:
                    st = await _info(c, {"type": "clearinghouseState", "user": user, **({"dex": d} if d else {})})
                    acct += float(st["marginSummary"]["accountValue"])
                    pos += [{"coin": p["position"]["coin"], "szi": p["position"]["szi"],
                             "value": p["position"]["positionValue"], "upnl": p["position"]["unrealizedPnl"]}
                            for p in st["assetPositions"]]
                    await asyncio.sleep(0.3)
                spot = await _info(c, {"type": "spotClearinghouseState", "user": user})
                acct += sum(float(b["total"]) for b in spot.get("balances", []) if b["coin"] in ("USDC", "USDH", "USDT0"))
                rec = {"ts": _now_iso(), "user": user, "note": note,
                       "pnl_all_time": float(pf["pnlHistory"][-1][1]) if pf["pnlHistory"] else None,
                       "volume": float(pf.get("vlm") or 0), "account_value": round(acct, 2), "positions": pos}
                with WATCH_LOG.open("a") as f:
                    f.write(json.dumps(rec) + "\n")
            except Exception as e:
                logger.warning(f"hl_insider: watch snapshot {user[:10]} failed: {e}")


async def watch_report():
    """One-off Telegram ping to Joris: first vs latest snapshot per watched wallet."""
    await watch_snapshot()
    try:
        rows = [json.loads(l) for l in WATCH_LOG.read_text().splitlines() if l.strip()]
    except FileNotFoundError:
        rows = []
    from .integrations import send_telegram, _esc
    lines = ["⏰ <b>Herinnering: een week stil gevolgd op Hyperliquid</b>"]
    for user, note in WATCH.items():
        rs = [r for r in rows if r["user"] == user and r.get("account_value")]
        if not rs:
            lines.append(f"{_esc(note)}: geen data")
            continue
        a, b = rs[0], rs[-1]
        dp = (b["pnl_all_time"] or 0) - (a["pnl_all_time"] or 0)
        pos = ", ".join(f"{p['coin']} {p['szi']} (uPnL {float(p['upnl']):+,.0f})" for p in b["positions"]) or "geen"
        lines.append(f"<b>{_esc(note)}</b>\n"
                     f"Winst sinds start: {a['pnl_all_time']:+,.0f} → {b['pnl_all_time']:+,.0f} "
                     f"(<b>{dp:+,.0f}</b> deze week)\n"
                     f"Saldo ${a['account_value']:,.0f} → ${b['account_value']:,.0f}, "
                     f"volume +${(b['volume'] - a['volume']) / 1e6:,.1f}M\n"
                     f"Nu open: {_esc(pos)}\n"
                     f"<a href=\"https://hypurrscan.io/address/{user}\">wallet</a>")
    lines.append("<i>Vraag Claude om de analyse: blijft hij winnen of valt hij terug?</i>")
    await send_telegram("\n\n".join(lines), disable_web_page_preview=True)
