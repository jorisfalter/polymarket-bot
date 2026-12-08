"""Listing-pump fade: LIVE execution on Hyperliquid (real money, tiny size).

Joris' explicit go, 2026-11-30: "ja, bouwen, met echt geld". Goal is an execution test
(real fills vs the backtest's mid + 0.25%), not profit. The paper lane in listing_fade.py
stays the reference; this module mirrors its ENTER/EXIT on the exchange.

Hard limits (do not raise without Joris):
- LEG_USD per leg: short the coin, long the same notional of BTC (hedge).
- 2x isolated (margin ~$5.50 per leg); max 1 live episode open.
- Stop-loss +STOP_PCT as a reduce-only trigger order resting on Hyperliquid itself.
- No new entry if equity < MIN_EQUITY_USD.
- Kill switch: LISTING_FADE_LIVE=1 in .env; anything else = off (restart the container).

The API wallet (HL_API_KEY) can trade but cannot withdraw. Do not trade this account by
hand: exits use market_close, which closes the whole coin/BTC position.
"""
from __future__ import annotations

import json
import os
import time
from typing import Dict, List, Optional

from loguru import logger

LEG_USD = 25.0          # Joris 5/12 "ok doen": $11 -> $25 per leg, still 1 open (HL minimum order $10)
LEVERAGE = 2
STOP_PCT = 20.0
MIN_EQUITY_USD = 40.0
ENTRY_WINDOW_MS = 10 * 60_000  # only mirror paper entries made in the last 10 min
MAX_LEG_USD = 35.0      # coarse size steps (e.g. ZEC) could overshoot LEG_USD: skip instead
SLIPPAGE = 0.02         # entry IoC limit
HTTP_TIMEOUT = 15        # SDK default is no timeout: one hung socket would block every cycle
EXIT_SLIPPAGE = 0.05    # exits must fill; retried every cycle until flat
# Liquidation: at 2x isolated on a 3x-max coin the short liquidates around +28%; the stop
# triggers at +20%, so a gap past it loses at most the leg margin (~$12.50).


# warnings for Telegram that have no journal record (stuck exit, failed step); drained by
# listing_fade.run_cycle, deduped per key per day
ALERTS: List[str] = []
_alerted: Dict[str, float] = {}


def _warn(key: str, text: str):
    if time.time() - _alerted.get(key, 0) > 86400:
        _alerted[key] = time.time()
        ALERTS.append(text)


def enabled() -> bool:
    import platform  # only the VPS container (Linux) trades; a Mac dev run never does
    return (os.environ.get("LISTING_FADE_LIVE") == "1" and platform.system() == "Linux"
            and bool(os.environ.get("HL_API_KEY")) and bool(os.environ.get("HL_ACCOUNT")))


def _clients():
    import eth_account
    from hyperliquid.exchange import Exchange
    from hyperliquid.info import Info
    from hyperliquid.utils import constants
    url = constants.MAINNET_API_URL
    info = Info(url, skip_ws=True, timeout=HTTP_TIMEOUT)
    wallet = eth_account.Account.from_key(os.environ["HL_API_KEY"])
    ex = Exchange(wallet, url, account_address=os.environ["HL_ACCOUNT"], timeout=HTTP_TIMEOUT)
    return info, ex


def _szd(info, coin: str) -> int:
    return info.asset_to_sz_decimals[info.name_to_asset(coin)]


def _px(info, coin: str, px: float) -> float:
    return round(float(f"{px:.5g}"), 6 - _szd(info, coin))


def _size(info, coin: str, px: float) -> float:
    d = _szd(info, coin)
    sz = round(LEG_USD / px, d)
    while sz * px < 10.2:
        sz = round(sz + 10 ** -d, d)
    return sz


def _filled(resp) -> Optional[Dict]:
    try:
        st = resp["response"]["data"]["statuses"][0]
        return st.get("filled")
    except Exception:
        return None


def _resting_oid(resp) -> Optional[int]:
    try:
        st = resp["response"]["data"]["statuses"][0]
        return (st.get("resting") or {}).get("oid")
    except Exception:
        return None


def _equity(info, account: str) -> float:
    eq = float(info.user_state(account)["marginSummary"]["accountValue"])
    try:
        for b in info.spot_user_state(account)["balances"]:
            if b["coin"] == "USDC":
                eq += float(b["total"])
    except Exception:
        pass
    return eq


def _position(info, account: str, coin: str) -> float:
    for p in info.user_state(account)["assetPositions"]:
        if p["position"]["coin"] == coin:
            return float(p["position"]["szi"])
    return 0.0


def _manual_coins() -> set:
    """Coins of Joris' manual positions on this account (2026-12-03: BTC short with trailing stop,
    `manual_trail.py`). The fade bot must never touch them: no orphan flatten, no leverage change,
    no BTC hedge that would net against them (exits use market_close = whole coin position)."""
    out = set()
    try:
        from .manual_trail import STATE, COIN
        st = json.loads(STATE.read_text())
        if st.get("active"):
            out.add(COIN)
    except Exception:
        pass
    try:  # 2026-12-08: open event trades (Joris' JA per trade) are manual too
        from .event_trader import held_coins
        out |= held_coins()
    except Exception:
        pass
    return out


def _hedge_coin(manual: set) -> Optional[str]:
    for c in ("BTC", "ETH"):  # ETH when BTC is taken by a manual position
        if c not in manual:
            return c
    return None


def _open_positions(info, account: str) -> Dict[str, float]:
    manual = _manual_coins()
    return {p["position"]["coin"]: float(p["position"]["szi"])
            for p in info.user_state(account)["assetPositions"]
            if float(p["position"]["szi"]) != 0 and p["position"]["coin"] not in manual}


def _flatten(info, ex, account: str, coins) -> List[str]:
    """Market-close the given coins; returns the coins still open afterwards."""
    for c in coins:
        try:
            if _position(info, account, c) != 0:
                ex.market_close(c, None, None, EXIT_SLIPPAGE)
        except Exception as e:
            logger.error(f"listing_fade live flatten {c}: {e}")
    time.sleep(2)
    return [c for c in coins if _position(info, account, c) != 0]


def _enter(info, ex, account: str, r: Dict) -> Dict:
    coin = r["coin"]
    open_pos = _open_positions(info, account)
    if open_pos:  # bot is the only trader: anything open here is an orphan, never stack on it
        return {"event": "LIVE_ERROR", "reason": f"account not flat before entry: {open_pos}"}
    eq = _equity(info, account)
    if eq < MIN_EQUITY_USD:
        return {"event": "LIVE_SKIP", "reason": f"equity {eq:.2f} < {MIN_EQUITY_USD}"}
    hedge = _hedge_coin(_manual_coins())
    if not hedge or coin in _manual_coins():
        return {"event": "LIVE_SKIP", "reason": "no free hedge coin / coin held manually"}
    mids = info.all_mids()
    px, btc = float(mids[coin]), float(mids[hedge])
    sz = _size(info, coin, px)
    if sz * px > MAX_LEG_USD:
        return {"event": "LIVE_SKIP", "reason": f"size step too coarse: {sz} x {px} > ${MAX_LEG_USD}"}
    entry_ms = int(time.time() * 1000)  # after the flat check: earlier exits' fills are older
    for c in (coin, hedge):
        lev = ex.update_leverage(LEVERAGE, c, False)
        if not isinstance(lev, dict) or lev.get("status") != "ok":
            return {"event": "LIVE_SKIP", "reason": f"leverage {c}: {str(lev)[:200]}"}
    f = _filled(ex.market_open(coin, False, sz, None, SLIPPAGE))
    if not f:
        left = _flatten(info, ex, account, [coin])  # IoC should leave nothing, but make sure
        return {"event": "LIVE_SKIP" if not left else "LIVE_ERROR", "reason": "short not filled", "mid": px,
                "left_open": left}
    short_sz, short_px = float(f["totalSz"]), float(f["avgPx"])
    fb = _filled(ex.market_open(hedge, True, _size(info, hedge, btc), None, SLIPPAGE))
    if not fb:
        left = _flatten(info, ex, account, [coin, hedge])
        return {"event": "LIVE_ERROR", "reason": f"{hedge} hedge not filled; flattened", "left_open": left}
    trig = _px(info, coin, short_px * (1 + STOP_PCT / 100))
    stop = ex.order(coin, True, short_sz, _px(info, coin, trig * 1.1),
                    {"trigger": {"triggerPx": trig, "isMarket": True, "tpsl": "sl"}}, reduce_only=True)
    if not _resting_oid(stop):  # no stop on the exchange = no trade
        left = _flatten(info, ex, account, [coin, hedge])
        return {"event": "LIVE_ERROR", "reason": f"stop not placed ({str(stop)[:200]}); flattened",
                "left_open": left, "short_px": short_px, "mid_at_order": px}
    return {"event": "LIVE_ENTER", "entry_ms": entry_ms, "short_sz": short_sz, "short_px": short_px, "mid_at_order": px,
            "slippage_pct": round((px / short_px - 1) * 100, 3),  # >0 = sold below mid (cost)
            "hedge": hedge, "btc_sz": float(fb["totalSz"]), "btc_px": float(fb["avgPx"]),
            "stop_trigger": trig, "stop_oid": _resting_oid(stop), "stop_resp": str(stop)[:300],
            "equity_before": round(eq, 2)}


def _realized(info, account: str, coin: str, since_ms: int, hedge: str = "BTC") -> Dict:
    fills = info.user_fills_by_time(account, since_ms)
    out = {"closed_pnl": 0.0, "fees": 0.0, "funding": 0.0}
    for f in fills:
        if f["coin"] in (coin, hedge):
            out["closed_pnl"] += float(f.get("closedPnl", 0))
            out["fees"] += float(f.get("fee", 0))
    try:
        for x in info.post("/info", {"type": "userFunding", "user": account, "startTime": since_ms}):
            if x["delta"]["coin"] in (coin, hedge):
                out["funding"] += float(x["delta"]["usdc"])
    except Exception:
        pass
    out["pnl_usd"] = round(out["closed_pnl"] - out["fees"] + out["funding"], 4)
    return {k: round(v, 4) for k, v in out.items()}


def _exit(info, ex, account: str, live: Dict, reason: str) -> Optional[Dict]:
    """Close both legs. Returns None (= retry next cycle) while anything is still open."""
    coin = live["coin"]
    hedge = live.get("hedge", "BTC")
    if hedge in _manual_coins():  # old episode hedged in BTC while a manual BTC position is open
        logger.error(f"listing_fade LIVE exit {coin}: hedge {hedge} is held manually; closing only {coin}")
        _warn(f"hedgeclash:{coin}", f"exit {coin}: hedge {hedge} zit in handmatige positie, alleen {coin} gesloten")
        hedge = None
    left = _flatten(info, ex, account, [coin] + ([hedge] if hedge else []))
    if left:
        logger.error(f"listing_fade LIVE exit {coin}: still open {left}, retrying next cycle")
        _warn(f"stuck:{coin}", f"exit {coin} lukt niet, nog open: {left} (probeert elke 2 min opnieuw)")
        return None
    if live.get("stop_oid"):
        try:
            ex.cancel(coin, live["stop_oid"])  # reduce-only, harmless if it lingers
        except Exception:
            pass
    rec = {"event": "LIVE_EXIT", "reason": reason, **_realized(info, account, coin, live["entry_ms"], hedge or "BTC")}
    rec["equity_after"] = round(_equity(info, account), 2)
    return rec


def step(journal: List[Dict], append, now_ms: int):
    """Mirror paper ENTER/EXIT on the exchange. Synchronous: call via asyncio.to_thread."""
    if not enabled():
        return
    account = os.environ["HL_ACCOUNT"]
    live_ent = {r["event_id"]: r for r in journal if r.get("event") == "LIVE_ENTER"}
    done = {r["event_id"] for r in journal if r.get("event") in ("LIVE_EXIT", "LIVE_SKIP", "LIVE_ERROR")}
    paper_exit = {r["event_id"]: r for r in journal if r.get("event") == "EXIT"}
    attempted = {r["event_id"]: r for r in journal if r.get("event") == "LIVE_ATTEMPT"}
    open_live = [e for e in live_ent if e not in done]
    crashed = [e for e in attempted if e not in live_ent and e not in done]
    todo_enter = [r for r in journal if r.get("event") == "ENTER" and r["event_id"] not in attempted
                  and r["event_id"] not in done and now_ms - r["entry_ms"] <= ENTRY_WINDOW_MS]
    info, ex = _clients()  # every cycle: the orphan sweep below must always run

    # an attempt without outcome = the process died mid-entry: never re-enter it.
    # Its positions (if any) are flattened by the orphan sweep below.
    for eid in crashed:
        append({"event": "LIVE_ERROR", "event_id": eid, "coin": attempted[eid]["coin"], "ts": _ts(),
                "reason": "entry interrupted (crash/restart)"})
        logger.error(f"listing_fade LIVE entry {attempted[eid]['coin']} was interrupted")

    for eid in list(open_live):
        live = live_ent[eid]
        try:
            if eid in paper_exit:
                reason = "paper_" + paper_exit[eid].get("reason", "exit")
            elif _position(info, account, live["coin"]) == 0:
                # confirm the stop really fired: its order must be gone too (guards a stale read)
                oids = {o["oid"] for o in info.frontend_open_orders(account)}
                if live.get("stop_oid") in oids:
                    logger.error(f"listing_fade LIVE {live['coin']}: position reads 0 but stop still resting; recheck next cycle")
                    continue
                reason = "exchange_stop"
            else:
                continue
            rec = _exit(info, ex, account, live, reason)
            if rec is None:
                continue
            append({**rec, "event_id": eid, "coin": live["coin"], "ts": _ts()})
            open_live.remove(eid)
            logger.warning(f"listing_fade LIVE EXIT {live['coin']} ({reason}): {rec.get('pnl_usd')} USD")
        except Exception as e:
            logger.error(f"listing_fade live exit {live['coin']} failed: {e}")
            _warn(f"exitfail:{live['coin']}", f"exit {live['coin']} faalt: {str(e)[:150]}")

    # orphan sweep: the bot is the only trader on this account, so with no live episode open
    # every position is an orphan (failed flatten, crash, false stop read): close it, every cycle
    if not open_live:
        try:
            orphans = _open_positions(info, account)
            if orphans:
                left = _flatten(info, ex, account, list(orphans))
                append({"event": "LIVE_ORPHAN", "ts": _ts(), "positions": orphans, "left_open": left})
                logger.error(f"listing_fade LIVE orphan positions {orphans}: flattened, left {left}")
                if left:
                    return  # do not open anything new while something is stuck
        except Exception as e:
            logger.error(f"listing_fade live orphan sweep failed: {e}")
            _warn("sweep", f"orphan-check faalt: {str(e)[:150]}")
            return

    for r in todo_enter:
        if open_live:
            append({"event": "LIVE_SKIP", "event_id": r["event_id"], "coin": r["coin"], "ts": _ts(),
                    "reason": "max 1 live episode open"})
            continue
        # mark the attempt BEFORE any order: a crash mid-entry must never lead to a second entry
        append({"event": "LIVE_ATTEMPT", "event_id": r["event_id"], "coin": r["coin"], "ts": _ts()})
        try:
            rec = _enter(info, ex, account, r)
        except Exception as e:
            # never leave an unmanaged position behind after a half-done entry
            rec = {"event": "LIVE_ERROR", "reason": str(e)[:300],
                   "left_open": _flatten(info, ex, account, [r["coin"]] + [c for c in ("BTC", "ETH") if c not in _manual_coins()][:1])}
        rec.setdefault("entry_ms", now_ms)
        rec.update({"event_id": r["event_id"], "coin": r["coin"], "ts": _ts()})
        append(rec)
        logger.warning(f"listing_fade {rec['event']} {r['coin']}: {rec.get('reason') or rec.get('short_px')}")
        if rec["event"] == "LIVE_ENTER":
            open_live.append(r["event_id"])


def _ts() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat()
