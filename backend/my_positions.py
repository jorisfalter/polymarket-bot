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
