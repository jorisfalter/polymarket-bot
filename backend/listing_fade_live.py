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

import os
import time
from typing import Dict, List, Optional

from loguru import logger

LEG_USD = 11.0          # Hyperliquid minimum order value is $10
LEVERAGE = 2
STOP_PCT = 20.0
MIN_EQUITY_USD = 15.0
ENTRY_WINDOW_MS = 10 * 60_000  # only mirror paper entries made in the last 10 min
SLIPPAGE = 0.02


def enabled() -> bool:
    return (os.environ.get("LISTING_FADE_LIVE") == "1"
            and bool(os.environ.get("HL_API_KEY")) and bool(os.environ.get("HL_ACCOUNT")))


def _clients():
    import eth_account
    from hyperliquid.exchange import Exchange
    from hyperliquid.info import Info
    from hyperliquid.utils import constants
    url = constants.MAINNET_API_URL
    info = Info(url, skip_ws=True)
    wallet = eth_account.Account.from_key(os.environ["HL_API_KEY"])
    ex = Exchange(wallet, url, account_address=os.environ["HL_ACCOUNT"])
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


def _enter(info, ex, account: str, r: Dict) -> Dict:
    coin = r["coin"]
    eq = _equity(info, account)
    if eq < MIN_EQUITY_USD:
        return {"event": "LIVE_SKIP", "reason": f"equity {eq:.2f} < {MIN_EQUITY_USD}"}
    mids = info.all_mids()
    px, btc = float(mids[coin]), float(mids["BTC"])
    for c in (coin, "BTC"):
        lev = ex.update_leverage(LEVERAGE, c, False)
        if not isinstance(lev, dict) or lev.get("status") != "ok":
            return {"event": "LIVE_SKIP", "reason": f"leverage {c}: {str(lev)[:200]}"}
    sz = _size(info, coin, px)
    f = _filled(ex.market_open(coin, False, sz, None, SLIPPAGE))
    if not f:
        return {"event": "LIVE_SKIP", "reason": "short not filled", "mid": px}
    short_sz, short_px = float(f["totalSz"]), float(f["avgPx"])
    fb = _filled(ex.market_open("BTC", True, _size(info, "BTC", btc), None, SLIPPAGE))
    if not fb:
        ex.market_close(coin, None, None, SLIPPAGE)
        return {"event": "LIVE_ERROR", "reason": "BTC hedge not filled; short closed again"}
    trig = _px(info, coin, short_px * (1 + STOP_PCT / 100))
    stop = ex.order(coin, True, short_sz, _px(info, coin, trig * 1.1),
                    {"trigger": {"triggerPx": trig, "isMarket": True, "tpsl": "sl"}}, reduce_only=True)
    return {"event": "LIVE_ENTER", "short_sz": short_sz, "short_px": short_px, "mid_at_order": px,
            "slippage_pct": round((px / short_px - 1) * 100, 3),
            "btc_sz": float(fb["totalSz"]), "btc_px": float(fb["avgPx"]),
            "stop_trigger": trig, "stop_oid": _resting_oid(stop), "stop_resp": str(stop)[:300],
            "equity_before": round(eq, 2)}


def _realized(info, account: str, coin: str, since_ms: int) -> Dict:
    fills = info.user_fills_by_time(account, since_ms)
    out = {"closed_pnl": 0.0, "fees": 0.0, "funding": 0.0}
    for f in fills:
        if f["coin"] in (coin, "BTC"):
            out["closed_pnl"] += float(f.get("closedPnl", 0))
            out["fees"] += float(f.get("fee", 0))
    try:
        for x in info.post("/info", {"type": "userFunding", "user": account, "startTime": since_ms}):
            if x["delta"]["coin"] in (coin, "BTC"):
                out["funding"] += float(x["delta"]["usdc"])
    except Exception:
        pass
    out["pnl_usd"] = round(out["closed_pnl"] - out["fees"] + out["funding"], 4)
    return {k: round(v, 4) for k, v in out.items()}


def _exit(info, ex, account: str, live: Dict, reason: str) -> Dict:
    coin = live["coin"]
    res = {}
    if _position(info, account, coin) != 0:
        res["coin_close"] = str(ex.market_close(coin, None, None, SLIPPAGE))[:200]
    if live.get("stop_oid"):
        try:
            ex.cancel(coin, live["stop_oid"])
        except Exception:
            pass
    if _position(info, account, "BTC") != 0:
        res["btc_close"] = str(ex.market_close("BTC", None, None, SLIPPAGE))[:200]
    time.sleep(2)
    left = {c: _position(info, account, c) for c in (coin, "BTC")}
    rec = {"event": "LIVE_EXIT", "reason": reason, **_realized(info, account, coin, live["entry_ms"] - 60_000),
           "left_open": {k: v for k, v in left.items() if v}}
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
    open_live = [e for e in live_ent if e not in done]
    todo_enter = [r for r in journal if r.get("event") == "ENTER" and r["event_id"] not in live_ent
                  and r["event_id"] not in done and now_ms - r["entry_ms"] <= ENTRY_WINDOW_MS]
    if not open_live and not todo_enter:
        return
    info, ex = _clients()

    for eid in open_live:
        live = live_ent[eid]
        try:
            if eid in paper_exit:
                reason = "paper_" + paper_exit[eid].get("reason", "exit")
            elif _position(info, account, live["coin"]) == 0:
                reason = "exchange_stop"
            else:
                continue
            rec = _exit(info, ex, account, live, reason)
            append({**rec, "event_id": eid, "coin": live["coin"], "ts": _ts()})
            logger.warning(f"listing_fade LIVE EXIT {live['coin']} ({reason}): {rec.get('pnl_usd')} USD")
        except Exception as e:
            logger.error(f"listing_fade live exit {live['coin']} failed: {e}")

    for r in todo_enter:
        if open_live:
            append({"event": "LIVE_SKIP", "event_id": r["event_id"], "coin": r["coin"], "ts": _ts(),
                    "reason": "max 1 live episode open"})
            continue
        try:
            rec = _enter(info, ex, account, r)
        except Exception as e:
            rec = {"event": "LIVE_ERROR", "reason": str(e)[:300]}
            # never leave an unmanaged position behind after a half-done entry
            for c in (r["coin"], "BTC"):
                try:
                    if _position(info, account, c) != 0:
                        ex.market_close(c, None, None, SLIPPAGE)
                        rec.setdefault("flattened", []).append(c)
                except Exception as e2:
                    rec["flatten_error"] = str(e2)[:200]
        rec.update({"event_id": r["event_id"], "coin": r["coin"], "ts": _ts(), "entry_ms": now_ms})
        append(rec)
        logger.warning(f"listing_fade {rec['event']} {r['coin']}: {rec.get('reason') or rec.get('short_px')}")
        if rec["event"] == "LIVE_ENTER":
            open_live.append(r["event_id"])


def _ts() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat()
