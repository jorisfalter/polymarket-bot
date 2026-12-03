"""Live view of Joris' Hyperliquid bot account (positions, stops, equity) for /positions.
Read-only. Cached a few seconds: the page polls and the IP is shared with the live bots."""
import json
import os
import time
from pathlib import Path
from typing import Dict

import httpx

H = "https://api.hyperliquid.xyz/info"
DEXS = [None, "xyz"]
_cache: Dict = {"t": 0, "data": None}
MANUAL = Path(__file__).resolve().parent.parent / "data" / "manual_trades.jsonl"


def _q(c, body):
    r = c.post(H, json=body)
    r.raise_for_status()
    return r.json()


def get_positions() -> Dict:
    if time.time() - _cache["t"] < 4 and _cache["data"]:
        return _cache["data"]
    acct = os.environ.get("HL_ACCOUNT", "0xf37fbcf0b3c1eec5553de890f7aacacd5aba4cf5")
    with httpx.Client(timeout=10) as c:
        mids = _q(c, {"type": "allMids"})
        orders = _q(c, {"type": "frontendOpenOrders", "user": acct})
        pos, margin_total, upnl_total = [], 0.0, 0.0
        for d in DEXS:
            st = _q(c, {"type": "clearinghouseState", "user": acct, **({"dex": d} if d else {})})
            if d:
                mids.update(_q(c, {"type": "allMids", "dex": d}))
            for p in st["assetPositions"]:
                q = p["position"]
                coin, szi = q["coin"], float(q["szi"])
                stops = [o for o in orders if o["coin"] == coin and o.get("isTrigger")]
                upnl = float(q["unrealizedPnl"])
                margin = float(q["marginUsed"])
                margin_total += margin
                upnl_total += upnl
                pos.append({"coin": coin, "side": "short" if szi < 0 else "long", "size": abs(szi),
                            "entry": float(q["entryPx"]), "mark": float(mids.get(coin, 0) or 0),
                            "value": float(q["positionValue"]), "upnl": upnl, "margin": margin,
                            "roe_pct": round(float(q["returnOnEquity"]) * 100, 2),
                            "lev": q["leverage"]["value"], "liq": float(q["liquidationPx"]) if q["liquidationPx"] else None,
                            "funding_paid": -float(q["cumFunding"]["sinceOpen"]),
                            "stops": [{"trigger": float(o["triggerPx"]), "type": o["orderType"]} for o in stops]})
        spot = _q(c, {"type": "spotClearinghouseState", "user": acct})
    usdc = sum(float(b["total"]) for b in spot["balances"] if b["coin"] == "USDC")
    manual = []
    try:
        manual = [json.loads(l) for l in MANUAL.read_text().splitlines() if l.strip()][-10:]
    except FileNotFoundError:
        pass
    data = {"ts": time.time(), "account": acct, "usdc": round(usdc, 2), "upnl": round(upnl_total, 2),
            "equity": round(usdc + upnl_total, 2), "margin": round(margin_total, 2),
            "btc": float(mids.get("BTC", 0)), "positions": pos, "manual": manual}
    _cache.update(t=time.time(), data=data)
    return data


_candles: Dict = {}


def get_candles(coin: str, hours: int = 24) -> Dict:
    """5-minute closes for the chart on /positions (cached 30 s per coin)."""
    hit = _candles.get(coin)
    if hit and time.time() - hit[0] < 30:
        return hit[1]
    end = int(time.time() * 1000)
    with httpx.Client(timeout=10) as c:
        rows = _q(c, {"type": "candleSnapshot", "req": {"coin": coin, "interval": "5m",
                                                         "startTime": end - hours * 3600_000, "endTime": end}})
    data = {"coin": coin, "points": [[r["t"], float(r["c"])] for r in rows],
            "open": float(rows[0]["o"]) if rows else None}
    _candles[coin] = (time.time(), data)
    return data


_closed: Dict = {"t": 0, "data": None}


def _ms(ts: str) -> int:
    from datetime import datetime
    return int(datetime.fromisoformat(ts).timestamp() * 1000)


def get_closed_trades() -> Dict:
    """Closed manual trades with their price path (1m), stop path and fills, for looking back."""
    mtime = MANUAL.stat().st_mtime if MANUAL.exists() else 0
    if time.time() - _closed["t"] < 120 and _closed["data"] and _closed.get("mtime") == mtime:
        return _closed["data"]
    try:
        rows = [json.loads(l) for l in MANUAL.read_text().splitlines() if l.strip()]
    except FileNotFoundError:
        rows = []
    acct = os.environ.get("HL_ACCOUNT", "0xf37fbcf0b3c1eec5553de890f7aacacd5aba4cf5")
    trades, cur = [], None
    for r in rows:
        if r["event"] == "OPEN":
            cur = {"coin": r["coin"], "side": r["side"], "sz": r["sz"], "entry": r["px"], "lev": r.get("lev"),
                   "open_ms": _ms(r["ts"]), "stops": [[_ms(r["ts"]), r["stop"]]]}
        elif cur and r["event"] == "MOVE_STOP":
            cur["stops"].append([_ms(r["ts"]), float(r["stop"])])
        elif cur and r["event"] in ("TRAIL_END", "CLOSE", "TIME_EXIT"):
            cur["end_ms"] = _ms(r["ts"])
            trades.append(cur)
            cur = None
    out = []
    with httpx.Client(timeout=15) as c:
        for t in trades:
            fills = _q(c, {"type": "userFillsByTime", "user": acct, "startTime": t["open_ms"] - 60_000,
                           "endTime": t["end_ms"] + 60_000})
            closes = [f for f in fills if f["coin"] == t["coin"] and f["dir"].startswith("Close")]
            opens = [f for f in fills if f["coin"] == t["coin"] and f["dir"].startswith("Open")]
            if closes:
                t["exit"] = float(closes[-1]["px"])
                t["exit_ms"] = closes[-1]["time"]
            t["pnl"] = round(sum(float(f["closedPnl"]) for f in closes), 2)
            t["fees"] = round(sum(float(f["fee"]) for f in closes + opens), 2)
            t["net"] = round(t["pnl"] - t["fees"], 2)
            s, e = t["open_ms"] - 90 * 60_000, t.get("exit_ms", t["end_ms"]) + 90 * 60_000
            k = _q(c, {"type": "candleSnapshot", "req": {"coin": t["coin"], "interval": "1m", "startTime": s, "endTime": e}})
            t["candles"] = [[x["t"], float(x["h"]), float(x["l"]), float(x["c"])] for x in k]
            out.append(t)
    data = {"trades": out[::-1]}
    _closed.update(t=time.time(), data=data, mtime=mtime)
    return data
