"""Event trader: a news event with a precedent-backed direction -> trade proposal on Telegram ->
Joris answers "JA <id>" -> real order on Hyperliquid with a stop on the exchange.

Joris 2026-12-08: "volatiliteit door events in de wereld die een duidelijke richting zullen
veroorzaken ... daar kopen we op in", then "ok" to: oil and BTC live with his JA per trade,
companies and other commodities on paper first.

Flow
- The news sentinel (headless Claude, scripts/sentinel.md) classifies an event and calls
  `docker exec polymarket-insider python -m backend.event_trader propose '<json>'`.
- `propose` checks the class against PLAYBOOK (direction, market, size, stop, hold are fixed per
  class; the sentinel cannot raise them), journals it and sends it to Telegram.
  * LIVE classes: proposal with an id, valid PROPOSAL_TTL_MIN minutes. Nothing happens without JA.
  * PAPER classes: opened at the mid on paper at once, scored at the end of the hold period.
- A scheduler job polls Telegram (getUpdates, only Joris' private chat) every 10 s:
  "JA <id>" opens, "NEE <id>" rejects, "SLUIT <id>" closes an open trade. A bare "JA"/"NEE"
  counts only when exactly one proposal is pending.
- The same job watches open trades: position gone = stop hit; hold period over = market close.

Safety
- Kill switch EVENT_TRADER_LIVE=1 in .env; without it a JA is journaled as paper.
- Isolated margin, caps MAX_MARGIN_USD / MAX_LEV, max MAX_OPEN live trades, never on a coin the
  account already holds (the listing-fade hedge, a manual short), never below MIN_EQUITY_USD.
- No stop resting on the exchange = position closed at once.
- A timeout on the entry order is resolved by reading the position (never left untracked).
- The listing-fade bot treats the coins of open event trades as manual (no orphan flatten).
Journal: data/event_trades.jsonl (append-only). State: data/event_trader_state.json.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import secrets
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from loguru import logger

DATA = Path(__file__).resolve().parent.parent / "data"
JOURNAL = DATA / "event_trades.jsonl"
STATE = DATA / "event_trader_state.json"
DEXS = ["", "xyz"]
HTTP_TIMEOUT = 15
SLIPPAGE = 0.01
EXIT_SLIPPAGE = 0.05
MAX_MARGIN_USD = 150.0
MAX_LEV = 5
MAX_OPEN = 1
MIN_EQUITY_USD = 120.0
PROPOSAL_TTL_MIN = 30
PAPER_MARGIN_USD = 100.0
ASSET_CLASSES = ["crypto", "stock", "index", "commodity", "fx", "bond", "pre_ipo"]

# Per class: fixed direction rules come from the research docs. "live" classes need Joris' JA.
PLAYBOOK: Dict[str, Dict] = {
    "oil_sustained_disruption": {
        "live": True, "coins": ["xyz:BRENTOIL", "xyz:CL"], "side": "long",
        "margin": 100, "lev": 5, "stop_pct": 6, "hold_days": 10,
        "precedent": "Aanhoudend wegvallend aanbod: 5/5, gem. +14,2% in 10 dagen (Hormuz mrt 2026, tankers jul 2026, Koerdistan 2023, Fort McMurray 2016). Abqaiq 2019 (snel hersteld) −11,9%.",
        "doc": "docs/research/oil-geo-spikes.md",
    },
    "btc_monetary_liquidity": {
        "live": True, "coins": ["BTC"], "side": "long",
        "margin": 100, "lev": 3, "stop_pct": 5, "hold_days": 10,
        "precedent": "Echte liquiditeitsoperatie (SVB+BTFP 2023, Treasury-buybacks 2026): n=2, gem. +10,8%; overige BTC+goud-triggers n=18 −1,2%. Praat is geen operatie.",
        "doc": "docs/research/macro-event-btc-bot.md",
    },
    # end-to-end check of the live path (Telegram JA -> order -> exchange stop -> time exit), ~$15
    "test_roundtrip": {
        "live": True, "coins": ["xyz:GOLD"], "side": "long",
        "margin": 5, "lev": 3, "stop_pct": 3, "hold_days": 0.0105,
        "precedent": "Test van de keten, geen marktvisie (~$15 positie, sluit na ~15 min).",
        "doc": "",
    },
    "gold_monetary_liquidity": {
        "live": False, "coins": ["xyz:GOLD"], "side": "long", "hold_days": 10,
        "precedent": "Goud na een echte geldoperatie (QE, noodfaciliteit, noodrenteverlaging) 2008-2023: n=9, gem. +2,6% in 10 dagen vanaf de eerste slotkoers, 7/9 positief. Oorlogsschokken: reactie +0,8%, daarna niets (d10 +0,5%, 6/11).",
        "doc": "docs/research/gold-events.md",
    },
    # catch-all (Joris 2026-12-08: "alle asset classes die hyperliquid heeft"): every material event
    # with a directional thesis on ANY Hyperliquid market becomes a paper trade, tagged by asset class
    # and event type, so we learn per class what works before anything goes live.
    "any_event": {
        "live": False, "coins": "*", "side": "either", "hold_days": 5,
        "precedent": "Nog geen precedent: papieren meting per asset class en eventtype.",
        "doc": "docs/research/event-trader.md",
    },
    # Joris 2026-12-09 ("buy the rumor, sell the news, ik wil dit doen"): an unverified rumour (X) moves a
    # market; trade in the rumour's direction, close on the news (confirmation or denial) via
    # `close <id>`, or after 1 day. Paper first: n=1 so far.
    "rumor_move": {
        "live": False, "coins": "*", "side": "either", "hold_days": 1,
        "precedent": "NET 8/12: 'Cloudflare hacked.' (X, 22:15 UTC) -> $367 naar $352,5; ontkenning/debunk na middernacht, ~$357 (short ~+3%, n=1). Gerucht dat al ontkend is = geen trade.",
        "doc": "docs/research/move-alerts.md",
    },
    "oil_supply_return": {
        "live": False, "coins": ["xyz:BRENTOIL", "xyz:CL"], "side": "short", "hold_days": 10,
        "precedent": "Ongetest: aanbod komt terug (heropening chokepoint, staakt-het-vuren met hervatte stroom). Spiegel van de disruptie-regel.",
        "doc": "docs/research/oil-geo-spikes.md",
    },
    "crypto_security_shock": {
        "live": False, "coins": ["BTC", "ETH"], "side": "short", "hold_days": 1,
        "precedent": "3/12/2026 NSA/post-quantum: eerste klap +$120 (n=1); de shorts daarna −$80. Eén trade per nieuwsfeit.",
        "doc": "docs/research/insider-flags-lessons.md",
    },
    "company_news_cascade": {
        "live": False, "coins": "xyz:*", "side": "either", "hold_days": 20,
        "precedent": "Nvidia/Huang nov 2026: −30% vs QQQ −2% in een maand (n=1). SEC-meldingen 2016-26: geen mechanische regel (eerste klap ≥5%: gem. +5%, mediaan −7%).",
        "doc": "docs/research/company-event-drift.md",
    },
    "commodity_supply_shock": {
        "live": False, "coins": "xyz:*", "side": "either", "hold_days": 10,
        "precedent": "Olie-regel toegepast op andere grondstoffen (koper, gas, metalen): alleen echt wegvallend aanbod; nog niet apart getest.",
        "doc": "docs/research/oil-geo-spikes.md",
    },
}

_pending_alerts: List[str] = []


# ---------- journal / state ----------

def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _append(rec: Dict):
    rec.setdefault("ts", _now())
    with JOURNAL.open("a") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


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


def _state() -> Dict:
    try:
        return json.loads(STATE.read_text())
    except Exception:
        return {}


def _save_state(st: Dict):
    STATE.write_text(json.dumps(st))


def _last_by_id() -> Dict[str, Dict]:
    """Latest record per id (the journal is append-only; status = event of the last record)."""
    out: Dict[str, Dict] = {}
    for r in _read():
        if r.get("id"):
            out[r["id"]] = {**out.get(r["id"], {}), **r}
    return out


def pending() -> List[Dict]:
    now = time.time()
    return [r for r in _last_by_id().values() if r["event"] == "PROPOSED" and r.get("expires", 0) > now]


def open_trades(paper: Optional[bool] = None) -> List[Dict]:
    rows = [r for r in _last_by_id().values() if r["event"] in ("OPEN", "PAPER_OPEN")]
    if paper is not None:
        rows = [r for r in rows if (r["event"] == "PAPER_OPEN") == paper]
    return rows


def held_coins() -> set:
    """Coins of open live event trades (the listing-fade bot must not touch them)."""
    return {r["coin"] for r in _last_by_id().values() if r["event"] in ("ENTERING", "APPROVED", "OPEN")}


def live_enabled() -> bool:
    import platform
    return (os.environ.get("EVENT_TRADER_LIVE") == "1" and platform.system() == "Linux"
            and bool(os.environ.get("HL_API_KEY")) and bool(os.environ.get("HL_ACCOUNT")))


# ---------- Hyperliquid ----------

def _clients():
    import eth_account
    from hyperliquid.exchange import Exchange
    from hyperliquid.info import Info
    from hyperliquid.utils import constants
    url = constants.MAINNET_API_URL
    info = Info(url, skip_ws=True, perp_dexs=DEXS, timeout=HTTP_TIMEOUT)
    wallet = eth_account.Account.from_key(os.environ["HL_API_KEY"])
    ex = Exchange(wallet, url, account_address=os.environ["HL_ACCOUNT"], perp_dexs=DEXS, timeout=HTTP_TIMEOUT)
    return info, ex


def _dex(coin: str) -> str:
    return coin.split(":")[0] if ":" in coin else ""


def _mid(coin: str) -> float:
    import httpx
    body = {"type": "allMids"}
    if _dex(coin):
        body["dex"] = _dex(coin)
    return float(httpx.post("https://api.hyperliquid.xyz/info", json=body, timeout=10).json()[coin])


def _szd(info, coin: str) -> int:
    return info.asset_to_sz_decimals[info.name_to_asset(coin)]


def _px(info, coin: str, px: float) -> float:
    return round(float(f"{px:.5g}"), 6 - _szd(info, coin))


def _pos(info, account: str, coin: str) -> Dict:
    for p in info.user_state(account, dex=_dex(coin))["assetPositions"]:
        if p["position"]["coin"] == coin:
            return p["position"]
    return {"szi": "0"}


def _equity(info, account: str) -> float:
    eq = 0.0
    for d in DEXS:
        try:
            eq += float(info.user_state(account, dex=d)["marginSummary"]["accountValue"])
        except Exception:
            pass
    try:
        eq += sum(float(b["total"]) for b in info.spot_user_state(account)["balances"] if b["coin"] == "USDC")
    except Exception:
        pass
    return eq


def _status0(resp) -> Dict:
    try:
        return resp["response"]["data"]["statuses"][0]
    except Exception:
        return {}


def _pnl(info, account: str, coin: str, since_ms: int) -> Dict:
    out = {"closed_pnl": 0.0, "fees": 0.0, "funding": 0.0}
    for f in info.user_fills_by_time(account, since_ms):
        if f["coin"] == coin:
            out["closed_pnl"] += float(f.get("closedPnl", 0))
            out["fees"] += float(f.get("fee", 0))
    try:
        for x in info.post("/info", {"type": "userFunding", "user": account, "startTime": since_ms}):
            if x["delta"]["coin"] == coin:
                out["funding"] += float(x["delta"]["usdc"])
    except Exception:
        pass
    out["pnl_usd"] = out["closed_pnl"] - out["fees"] + out["funding"]
    return {k: round(v, 4) for k, v in out.items()}


# ---------- propose ----------

def _p(px: float) -> str:
    return f"{px:,.0f}" if px >= 1000 else (f"{px:,.2f}" if px >= 1 else f"{px:.4g}")


def _fmt_usd(x: float) -> str:
    return f"${x:,.0f}" if abs(x) >= 100 else f"${x:,.2f}"


def propose(p: Dict) -> Dict:
    """p: {class, coin, side?, event, thesis, invalidation, source?, confidence?}"""
    cls = p.get("class")
    pb = PLAYBOOK.get(cls)
    if not pb:
        raise SystemExit(f"unknown class {cls}; known: {', '.join(PLAYBOOK)}")
    coin = p.get("coin", "")
    if pb["coins"] == "*":
        if p.get("asset_class") not in ASSET_CLASSES:
            raise SystemExit(f"{cls} needs asset_class in {ASSET_CLASSES}")
        if not p.get("event_type"):
            raise SystemExit(f"{cls} needs event_type (short label, e.g. mine_closure, fx_intervention)")
        try:
            _mid(coin)
        except Exception:
            raise SystemExit(f"{coin} is not a Hyperliquid market (main dex: BTC; HIP-3: xyz:GOLD, io:OAI)")
    elif pb["coins"] == "xyz:*":
        if not coin.startswith("xyz:"):
            raise SystemExit("this class needs an xyz: market")
    elif coin not in pb["coins"]:
        raise SystemExit(f"{cls}: coin must be one of {pb['coins']}")
    side = pb["side"] if pb["side"] != "either" else p.get("side")
    if side not in ("long", "short"):
        raise SystemExit("side must be long or short")
    for k in ("event", "thesis", "invalidation"):
        if not p.get(k):
            raise SystemExit(f"missing {k}")
    if any(r["coin"] == coin and r.get("cls") == cls for r in pending() + open_trades()):
        raise SystemExit(f"already a pending/open {cls} trade on {coin} (one trade per news event)")
    mid = _mid(coin)
    rec = {"id": secrets.token_hex(2), "cls": cls, "coin": coin, "side": side, "event_text": p["event"][:400],
           "thesis": p["thesis"][:600], "invalidation": p["invalidation"][:300], "source": p.get("source", "")[:300],
           "confidence": p.get("confidence"), "mid_at_proposal": mid, "hold_days": pb["hold_days"],
           "precedent": pb["precedent"], "asset_class": p.get("asset_class"), "event_type": p.get("event_type")}
    if pb["coins"] == "*" and p.get("hold_days"):
        rec["hold_days"] = max(1, min(20, float(p["hold_days"])))
    link = f"<a href=\"https://app.hyperliquid.xyz/trade/{coin}\">{coin}</a>"
    from .integrations import _esc
    if pb["live"]:
        rec.update({"event": "PROPOSED", "margin": pb["margin"], "lev": pb["lev"], "stop_pct": pb["stop_pct"],
                    "expires": time.time() + PROPOSAL_TTL_MIN * 60})
        stop_px = mid * (1 - pb["stop_pct"] / 100) if side == "long" else mid * (1 + pb["stop_pct"] / 100)
        msg = (f"🎯 <b>Event-trade voorstel #{rec['id']}</b>\n"
               f"<b>{side.upper()} {link}</b> nu {_p(mid)} · {_fmt_usd(pb['margin'])} inzet × {pb['lev']}x "
               f"(~{_fmt_usd(pb['margin'] * pb['lev'])}) · stop −{pb['stop_pct']}% (~{_p(stop_px)}, op de beurs, "
               f"max verlies ~{_fmt_usd(pb['margin'] * pb['lev'] * pb['stop_pct'] / 100)}) · uit na {pb['hold_days']} dagen\n\n"
               f"📰 {_esc(rec['event_text'])}\n"
               f"💡 {_esc(rec['thesis'])}\n"
               f"📚 {_esc(pb['precedent'])}\n"
               f"❌ Invalidatie: {_esc(rec['invalidation'])}\n\n"
               f"Antwoord <b>JA {rec['id']}</b> of <b>NEE {rec['id']}</b> (geldig {PROPOSAL_TTL_MIN} min)."
               + ("" if live_enabled() else "\n<i>(EVENT_TRADER_LIVE staat uit: JA wordt een papieren trade)</i>"))
    else:
        rec.update({"event": "PAPER_OPEN", "entry_px": mid, "margin": PAPER_MARGIN_USD, "lev": 1,
                    "entry_ts": time.time(), "close_at": time.time() + rec["hold_days"] * 86400})
        msg = (f"📝 <b>Papieren event-trade #{rec['id']}</b>: {side.upper()} {link} @ {_p(mid)}, "
               f"{rec['hold_days']:g} dagen.\n📰 {_esc(rec['event_text'])}\n💡 {_esc(rec['thesis'])}\n"
               f"📚 {_esc(pb['precedent'])}\n❌ {_esc(rec['invalidation'])}\n"
               f"<i>Klasse {cls} is nog papier; wil je toch echt traden, zeg het in de chat.</i>")
    _append(rec)
    if cls != "any_event":  # catch-all paper trades stay quiet: Friday summary only
        _pending_alerts.append(msg)
    return rec


def weekly_lines() -> List[str]:
    """For the Friday Telegram summary: paper/live event trades closed in the last 7 days + open ones."""
    cut = time.time() - 7 * 86400
    rows = _last_by_id().values()
    closed = [r for r in rows if r["event"] in ("CLOSED", "PAPER_CLOSED")
              and datetime.fromisoformat(r["ts"]).timestamp() >= cut and r.get("cls") != "test_roundtrip"]
    opened = [r for r in rows if r["event"] in ("OPEN", "PAPER_OPEN")]
    if not closed and not opened:
        return []
    out = [f"<b>Event-trader</b>: {len(opened)} open, {len(closed)} gesloten deze week"]
    for r in closed[:10]:
        res = f"{r['ret_pct']:+.1f}%" if r["event"] == "PAPER_CLOSED" else f"{r['pnl_usd']:+.2f} USD (echt)"
        out.append(f"• {r.get('asset_class') or r['cls']}/{r.get('event_type') or ''} {r['side']} {r['coin']}: {res}")
    by = {}
    for r in [x for x in rows if x["event"] == "PAPER_CLOSED"]:
        k = r.get("asset_class") or r["cls"]
        by.setdefault(k, []).append(r["ret_pct"])
    if by:
        out.append("Tot nu toe per klasse: " + ", ".join(f"{k} {sum(v)/len(v):+.1f}% (n={len(v)})" for k, v in sorted(by.items())))
    return out


# ---------- execute / close ----------

def _open_live(prop: Dict) -> Dict:
    pid, coin, side = prop["id"], prop["coin"], prop["side"]
    margin = min(float(prop["margin"]), MAX_MARGIN_USD)
    lev = min(int(prop["lev"]), MAX_LEV)
    if len(open_trades(paper=False)) >= MAX_OPEN:
        return {"id": pid, "event": "SKIPPED", "reason": f"al {MAX_OPEN} live event-trade open"}
    info, ex = _clients()
    account = os.environ["HL_ACCOUNT"]
    if float(_pos(info, account, coin)["szi"]) != 0:
        return {"id": pid, "event": "SKIPPED", "reason": f"account heeft al een {coin}-positie (listing-fade-hedge of handmatig)"}
    eq = _equity(info, account)
    if eq < MIN_EQUITY_USD:
        return {"id": pid, "event": "SKIPPED", "reason": f"equity ${eq:.0f} < ${MIN_EQUITY_USD:.0f}"}
    r = ex.update_leverage(lev, coin, is_cross=False)
    if not isinstance(r, dict) or r.get("status") != "ok":
        return {"id": pid, "event": "SKIPPED", "reason": f"leverage niet gezet: {str(r)[:200]}"}
    mid = float(info.all_mids(dex=_dex(coin))[coin])
    d = _szd(info, coin)
    sz = round(margin * lev / mid, d)
    while sz * mid < 10.5:
        sz = round(sz + 10 ** -d, d)
    entry_ms = int(time.time() * 1000)
    # mark the coin as held BEFORE the order, so the listing-fade orphan sweep never sees it unowned
    _append({"id": pid, "event": "ENTERING", "coin": coin, "entry_ms": entry_ms})
    try:
        f = _status0(ex.market_open(coin, side == "long", sz, None, SLIPPAGE)).get("filled")
    except Exception as e:  # timeout: the order may still have filled
        logger.warning(f"event_trader {pid}: entry error {e}; reading position")
        f = None
    p = _pos(info, account, coin)
    held = float(p["szi"])
    if not f and held == 0:
        return {"id": pid, "event": "SKIPPED", "reason": "order niet gevuld (IoC)", "mid": mid}
    fill_sz, fill_px = abs(held), float(p.get("entryPx") or (f or {}).get("avgPx"))
    trig = _px(info, coin, fill_px * (1 - prop["stop_pct"] / 100) if side == "long" else fill_px * (1 + prop["stop_pct"] / 100))
    limit = _px(info, coin, trig * (0.9 if side == "long" else 1.1))
    stop = ex.order(coin, side != "long", fill_sz, limit,
                    {"trigger": {"triggerPx": trig, "isMarket": True, "tpsl": "sl"}}, reduce_only=True)
    oid = (_status0(stop).get("resting") or {}).get("oid")
    if not oid:  # no stop on the exchange = no trade
        ex.market_close(coin, None, None, EXIT_SLIPPAGE)
        time.sleep(2)
        left = float(_pos(info, account, coin)["szi"])
        return {"id": pid, "event": "ERROR", "reason": f"stop niet geplaatst ({str(stop)[:200]}); direct gesloten",
                "left_open": left, **_pnl(info, account, coin, entry_ms)}
    return {"id": pid, "event": "OPEN", "coin": coin, "side": side, "sz": fill_sz, "entry_px": fill_px,
            "mid_at_order": mid, "margin": margin, "lev": lev, "stop_px": trig, "stop_oid": oid,
            "entry_ms": entry_ms, "entry_ts": time.time(),
            "close_at": time.time() + prop["hold_days"] * 86400, "equity_before": round(eq, 2)}


def _close_live(t: Dict, reason: str) -> Optional[Dict]:
    info, ex = _clients()
    account = os.environ["HL_ACCOUNT"]
    coin = t["coin"]
    if float(_pos(info, account, coin)["szi"]) != 0:
        try:
            ex.market_close(coin, None, None, EXIT_SLIPPAGE)
        except Exception as e:
            logger.warning(f"event_trader close {t['id']}: {e}")
        time.sleep(2)
        if float(_pos(info, account, coin)["szi"]) != 0:
            return None  # retry next cycle
    for o in info.frontend_open_orders(account, dex=_dex(coin)):
        if o["coin"] == coin and o.get("isTrigger"):
            try:
                ex.cancel(coin, o["oid"])
            except Exception:
                pass
    return {"id": t["id"], "event": "CLOSED", "reason": reason, **_pnl(info, account, coin, t["entry_ms"])}


def _paper_close(t: Dict, reason: str) -> Dict:
    px = _mid(t["coin"])
    ret = (px / t["entry_px"] - 1) * (1 if t["side"] == "long" else -1)
    return {"id": t["id"], "event": "PAPER_CLOSED", "reason": reason, "exit_px": px,
            "ret_pct": round(ret * 100, 2), "pnl_usd": round(PAPER_MARGIN_USD * ret, 2)}


def _msg_close(t: Dict, r: Dict) -> str:
    link = f"<a href=\"https://app.hyperliquid.xyz/trade/{t['coin']}\">{t['coin']}</a>"
    if r["event"] == "PAPER_CLOSED":
        return (f"📝 <b>Papieren event-trade #{t['id']} gesloten</b> ({r['reason']}): {t['side'].upper()} {link} "
                f"{_p(t['entry_px'])} → {_p(r['exit_px'])} = <b>{r['ret_pct']:+.2f}%</b>")
    return (f"🎯 <b>Event-trade #{t['id']} gesloten</b> ({r['reason']}): {t['side'].upper()} {link} · "
            f"resultaat <b>{r['pnl_usd']:+,.2f} USD</b> (incl. kosten en funding)")


def _handle_command(text: str):
    m = re.match(r"^\s*(ja|nee|sluit)\b\s*#?([0-9a-f]{4})?\s*$", text.strip().lower())
    if not m:
        return
    cmd, pid = m.group(1), m.group(2)
    if cmd in ("ja", "nee"):
        cands = pending()
        if pid:
            cands = [c for c in cands if c["id"] == pid]
        if len(cands) != 1:
            if pid or cands:
                _pending_alerts.append(f"🤔 '{text.strip()}': {'geen geldig voorstel met dat id (verlopen?)' if pid else 'meerdere voorstellen open, zet het id erbij'}.")
            return
        prop = cands[0]
        if cmd == "nee":
            _append({"id": prop["id"], "event": "REJECTED"})
            _pending_alerts.append(f"👍 Voorstel #{prop['id']} afgewezen.")
            return
        if not live_enabled():
            rec = {"id": prop["id"], "event": "PAPER_OPEN", "entry_px": _mid(prop["coin"]), "margin": PAPER_MARGIN_USD,
                   "lev": 1, "entry_ts": time.time(), "close_at": time.time() + prop["hold_days"] * 86400,
                   "note": "JA maar EVENT_TRADER_LIVE uit"}
            _append(rec)
            _pending_alerts.append(f"📝 #{prop['id']}: live staat uit, als papieren trade gestart @ {_p(rec['entry_px'])}.")
            return
        _append({"id": prop["id"], "event": "APPROVED"})
        try:
            rec = _open_live(prop)
        except Exception as e:
            logger.exception("event_trader open")
            rec = {"id": prop["id"], "event": "ERROR", "reason": f"{type(e).__name__}: {str(e)[:200]}"}
        _append(rec)
        link = f"<a href=\"https://app.hyperliquid.xyz/trade/{prop['coin']}\">{prop['coin']}</a>"
        if rec["event"] == "OPEN":
            _pending_alerts.append(
                f"✅ <b>Event-trade #{prop['id']} open</b>: {prop['side'].upper()} {link} {rec['sz']} @ {_p(rec['entry_px'])} "
                f"({rec['lev']}x isolated, {_fmt_usd(rec['margin'])} inzet). Stop {_p(rec['stop_px'])} staat op de beurs. "
                f"Sluit automatisch na {prop['hold_days']} dagen; eerder sluiten: <b>SLUIT {prop['id']}</b>.")
        else:
            _pending_alerts.append(f"⚠️ Event-trade #{prop['id']} niet geopend: {rec.get('reason')}")
        return
    # sluit
    trades = open_trades()
    if pid:
        trades = [t for t in trades if t["id"] == pid]
    if len(trades) != 1:
        _pending_alerts.append("🤔 Welke trade? Zet het id erbij (SLUIT abcd)." if trades else "🤔 Geen open event-trade.")
        return
    t = trades[0]
    r = _paper_close(t, "handmatig") if t["event"] == "PAPER_OPEN" else _close_live(t, "handmatig (SLUIT)")
    if r is None:
        _pending_alerts.append(f"⚠️ Sluiten van #{t['id']} lukt nog niet, probeert opnieuw.")
        return
    _append(r)
    _pending_alerts.append(_msg_close(t, r))


# ---------- loops ----------

def _poll_telegram():
    from .config import settings
    import httpx
    if not settings.telegram_bot_token or not settings.telegram_chat_id:
        return
    st = _state()
    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/getUpdates"
    params = {"timeout": 0, "allowed_updates": json.dumps(["message"])}
    if st.get("offset"):
        params["offset"] = st["offset"]
    res = httpx.get(url, params=params, timeout=15).json()
    for u in res.get("result", []):
        st["offset"] = u["update_id"] + 1
        _save_state(st)  # before handling: a crash must never re-run a JA
        m = u.get("message") or {}
        if str((m.get("chat") or {}).get("id")) != str(settings.telegram_chat_id):
            continue
        if m.get("date", 0) < time.time() - 600:  # stale (bot was down): never act on old commands
            continue
        _handle_command(m.get("text") or "")


def _watch():
    now = time.time()
    for t in open_trades():
        if t["event"] == "PAPER_OPEN":
            if now >= t["close_at"]:
                r = _paper_close(t, f"{t.get('hold_days', '?'):g} dagen om")
                _append(r)
                if t.get("cls") != "any_event":
                    _pending_alerts.append(_msg_close(t, r))
            continue
        if not live_enabled():
            continue
        info, _ = _clients()
        held = float(_pos(info, os.environ["HL_ACCOUNT"], t["coin"])["szi"])
        if held == 0:
            r = _close_live(t, "stop geraakt of extern gesloten")
        elif now >= t["close_at"]:
            r = _close_live(t, "houdtijd om")
        else:
            continue
        if r:
            _append(r)
            _pending_alerts.append(_msg_close(t, r))
    for p in [r for r in _last_by_id().values() if r["event"] == "PROPOSED" and r.get("expires", 0) <= now]:
        _append({"id": p["id"], "event": "EXPIRED"})


_tries: Dict[str, int] = {}


async def _flush():
    from .integrations import send_telegram
    while _pending_alerts:
        msg = _pending_alerts[0]
        ok = await send_telegram(msg, disable_web_page_preview=True)
        if ok or _tries.get(msg, 0) >= 10:
            _pending_alerts.pop(0)
            _tries.pop(msg, None)
        else:
            _tries[msg] = _tries.get(msg, 0) + 1
            break


_last_watch = 0.0


async def run_cycle():
    """Every 10 s: Telegram commands; every 60 s: watch open trades."""
    global _last_watch
    try:
        await asyncio.to_thread(_poll_telegram)
    except Exception as e:
        logger.warning(f"event_trader telegram poll: {e}")
    if time.time() - _last_watch >= 60:
        _last_watch = time.time()
        try:
            await asyncio.to_thread(_watch)
        except Exception as e:
            logger.error(f"event_trader watch: {e}")
    # proposals written by the CLI (sentinel, another process) are sent from here
    st = _state()
    sent = set(st.get("sent", []))
    for r in _read():
        key = f"{r.get('id')}:{r.get('event')}"
        if r.get("event") in ("PROPOSED", "PAPER_OPEN", "PAPER_CLOSED") and r.get("msg") and key not in sent:
            _pending_alerts.append(r["msg"])
            sent.add(key)
    if len(sent) != len(st.get("sent", [])):
        st = _state()
        st["sent"] = sorted(sent)[-500:]
        _save_state(st)
    await _flush()


def get_status() -> Dict:
    rows = _read()
    return {"live_enabled": live_enabled(), "pending": pending(), "open": open_trades(),
            "closed": [r for r in _last_by_id().values() if r["event"] in ("CLOSED", "PAPER_CLOSED")],
            "playbook": {k: {kk: v[kk] for kk in ("live", "coins", "side", "hold_days")} for k, v in PLAYBOOK.items()},
            "journal_lines": len(rows)}


def _cli():
    if len(sys.argv) < 2:
        raise SystemExit("usage: propose '<json>' | close <id> [reason] | status | classes")
    cmd = sys.argv[1]
    if cmd == "propose":
        rec = propose(json.loads(sys.argv[2]))
        # CLI runs in a separate process: hand the message to the app loop via the journal
        rec["msg"] = _pending_alerts.pop() if _pending_alerts else ""
        _append({"id": rec["id"], "event": rec["event"], "msg": rec["msg"]})
        print(json.dumps({"id": rec["id"], "event": rec["event"], "coin": rec["coin"], "side": rec["side"]}))
    elif cmd == "close":
        # paper trades only (sentinel: rumour confirmed/denied = "sell the news"); live ones close via SLUIT <id>
        tid, reason = sys.argv[2], (sys.argv[3] if len(sys.argv) > 3 else "gesloten door sentinel")
        t = next((x for x in open_trades() if x["id"] == tid), None)
        if not t:
            raise SystemExit(f"no open trade {tid}")
        if t["event"] != "PAPER_OPEN":
            raise SystemExit("live trade: only Joris closes it (SLUIT <id>)")
        r = _paper_close(t, reason[:200])
        r["msg"] = _msg_close(t, r) if t.get("cls") != "any_event" else ""
        _append(r)
        print(json.dumps({"id": tid, "event": r["event"], "ret_pct": r.get("ret_pct")}))
    elif cmd == "status":
        print(json.dumps(get_status(), indent=1, default=str)[:6000])
    elif cmd == "classes":
        for k, v in PLAYBOOK.items():
            print(f"{k}: {'LIVE (JA nodig)' if v['live'] else 'papier'} · {v['side']} · {v['coins']} · {v['hold_days']}d — {v['precedent']}")


if __name__ == "__main__":
    _cli()
