"""Trailing stop for Joris' manual BTC short (approved in chat 2026-12-03: "verplaats de stop als
BTC verder daalt"). Runs every minute in the app scheduler.

Rule: track the lowest BTC mid since the short opened. Wanted stop =
  min(current stop, low * (1 + TRAIL_PCT), entry once low <= entry * (1 - BE_PCT)).
The stop only ever moves DOWN (less risk / locked profit), never up. A move is made only when it
improves the stop by >= MIN_STEP_USD. Order of operations: place the new reduce-only stop first,
cancel the old one only after the new one rests, so the position is never without a stop.
When the position is gone (stop hit or closed by hand) leftover BTC trigger orders are cancelled
and the trail stops. Journal: data/manual_trades.jsonl. State: data/manual_trail.json."""
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Optional

from loguru import logger

DATA = Path(__file__).resolve().parent.parent / "data"
J = DATA / "manual_trades.jsonl"
STATE = DATA / "manual_trail.json"
COIN = "BTC"
TRAIL_PCT = 0.025      # stop 2.5% above the lowest price seen
BE_PCT = 0.015         # after a 1.5% fall: stop at least at entry (no loss possible)
MIN_STEP_USD = 50      # don't churn orders for tiny moves
ALERTS = []


def _ts():
    return datetime.now(timezone.utc).isoformat()


def _log(rec: Dict):
    rec["ts"] = _ts()
    with J.open("a") as f:
        f.write(json.dumps(rec) + "\n")


def _clients():
    import eth_account
    from hyperliquid.exchange import Exchange
    from hyperliquid.info import Info
    from hyperliquid.utils import constants
    info = Info(constants.MAINNET_API_URL, skip_ws=True, timeout=15)
    ex = Exchange(eth_account.Account.from_key(os.environ["HL_API_KEY"]), constants.MAINNET_API_URL,
                  account_address=os.environ["HL_ACCOUNT"], timeout=15)
    return info, ex


def _state() -> Dict:
    try:
        return json.loads(STATE.read_text())
    except Exception:
        return {}


def step():
    """Synchronous; call via asyncio.to_thread."""
    st = _state()
    if not st.get("active"):
        return
    acct = os.environ.get("HL_ACCOUNT")
    if not acct or not os.environ.get("HL_API_KEY"):
        return
    info, ex = _clients()
    pos = [p["position"] for p in info.user_state(acct)["assetPositions"] if p["position"]["coin"] == COIN]
    stops = [o for o in info.frontend_open_orders(acct) if o["coin"] == COIN and o.get("isTrigger")]
    if not pos or float(pos[0]["szi"]) >= 0:
        for o in stops:
            ex.cancel(COIN, o["oid"])
        st["active"] = False
        STATE.write_text(json.dumps(st))
        _log({"event": "TRAIL_END", "reason": "position closed", "cancelled": [o["oid"] for o in stops]})
        ALERTS.append(f"🛑 <b>BTC-short gesloten</b> (stop geraakt of handmatig). Trailing stop uit. "
                      f"Laagste koers gezien: ${st.get('low', 0):,.0f}.")
        return
    sz = abs(float(pos[0]["szi"]))
    entry = float(pos[0]["entryPx"])
    # time exit (Joris 3/12: react to the news, hold through the US day, then out)
    if st.get("close_at") and time.time() >= st["close_at"]:
        r = ex.market_close(COIN, None, None, 0.03)
        time.sleep(2)
        left = [p for p in info.user_state(acct)["assetPositions"] if p["position"]["coin"] == COIN
                and float(p["position"]["szi"]) < 0]
        _log({"event": "TIME_EXIT", "resp": str(r)[:300], "left": bool(left)})
        if left:
            ALERTS.append("⚠️ BTC-short sluiten op tijd mislukt, probeer opnieuw over 1 min.")
            return
        for o in info.frontend_open_orders(acct):
            if o["coin"] == COIN and o.get("isTrigger"):
                ex.cancel(COIN, o["oid"])
        fills = [f for f in info.user_fills_by_time(acct, int(time.time() * 1000) - 120_000) if f["coin"] == COIN]
        pnl = sum(float(f.get("closedPnl", 0)) - float(f.get("fee", 0)) for f in fills)
        px = fills[-1]["px"] if fills else "?"
        st["active"] = False
        STATE.write_text(json.dumps(st))
        ALERTS.append(f"⏰ <b>BTC-short gesloten op tijd</b> @ ${px} · resultaat <b>{pnl:+,.2f} USD</b>.")
        return
    mid = float(info.all_mids()[COIN])
    st["low"] = min(st.get("low") or mid, mid)
    cur = min((float(o["triggerPx"]) for o in stops), default=None)
    want = st["low"] * (1 + TRAIL_PCT)
    if st["low"] <= entry * (1 - BE_PCT):
        want = min(want, entry)
    want = float(round(want))
    STATE.write_text(json.dumps(st))
    if cur is not None and cur - want < MIN_STEP_USD:
        return
    if want <= mid * 1.003:  # never place a stop at/under the market: it would fire at once
        return
    r = ex.order(COIN, True, sz, round(want * 1.05), {"trigger": {"triggerPx": want, "isMarket": True, "tpsl": "sl"}},
                 reduce_only=True)
    s = r.get("response", {}).get("data", {}).get("statuses", [{}])[0] if isinstance(r, dict) else {}
    if "resting" not in s:
        _log({"event": "TRAIL_FAIL", "want": want, "resp": str(r)[:300]})
        ALERTS.append(f"⚠️ Trailing stop BTC verplaatsen naar ${want:,.0f} mislukt; oude stop ${cur:,.0f} blijft staan.")
        return
    for o in stops:
        ex.cancel(COIN, o["oid"])
    locked = (entry - want) * sz
    _log({"event": "MOVE_STOP", "coin": COIN, "stop": want, "old": cur, "low": st["low"], "mid": mid,
          "oid": s["resting"]["oid"], "auto": True})
    ALERTS.append(f"📉 <b>BTC-stop omlaag</b>: ${cur:,.0f} → <b>${want:,.0f}</b> (koers ${mid:,.0f}, laagste ${st['low']:,.0f}). "
                  + (f"Winst vastgezet: <b>+${locked:,.0f}</b>." if locked >= 0 else f"Max verlies nu ${-locked:,.0f}."))


async def run_cycle():
    import asyncio
    try:
        await asyncio.to_thread(step)
    except Exception as e:
        logger.error(f"manual_trail: {e}")
    if ALERTS:
        from .integrations import send_telegram
        while ALERTS:
            await send_telegram(ALERTS.pop(0), disable_web_page_preview=True)
