"""Follow one flagged Hyperliquid wallet with a tiny real-money position (Joris' gut call).

Joris 2026-11-30, after the io:MU flag (fresh app wallet, $79k Micron short): "go 5x ... niet
in de io markt, naar de liquide markt ... sluiten wanneer hij sluit". So we copy the *direction*
on the liquid market (xyz:MU) with $5 margin at 5x isolated, and close as soon as the target no
longer holds the same side on its own market.

Safety:
- Real money, outside the listing-fade exception: only copies opened explicitly via the CLI
  (`python -m backend.hl_copy open ...`), each one approved by Joris. Kill switch HL_COPY_LIVE=1.
- Isolated margin: the most we can lose per copy is its margin.
- Only touches coins of its own open copies (the listing-fade bot only looks at the main dex,
  this one only at HIP-3 dexes, so they never see each other's positions).
- A failed read of the target is "no information", never "target closed". Closing needs two
  consecutive reads (>= 2 min apart) that show the target flat or flipped.
Journal: data/hl_copy.jsonl (append-only).
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from loguru import logger

JOURNAL = Path(__file__).resolve().parent.parent / "data" / "hl_copy.jsonl"
DEXS = ["", "xyz", "io"]
HTTP_TIMEOUT = 15
SLIPPAGE = 0.01
EXIT_SLIPPAGE = 0.05
MAX_MARGIN_USD = 10.0
MAX_LEV = 10
CONFIRM_READS = 2
_miss: Dict[str, int] = {}
_alerted: Dict[str, float] = {}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _append(rec: Dict):
    JOURNAL.parent.mkdir(parents=True, exist_ok=True)
    with JOURNAL.open("a") as f:
        f.write(json.dumps(rec) + "\n")


def _read() -> List[Dict]:
    if not JOURNAL.exists():
        return []
    return [json.loads(l) for l in JOURNAL.read_text().splitlines() if l.strip()]


def enabled() -> bool:
    import platform
    return (os.environ.get("HL_COPY_LIVE") == "1" and platform.system() == "Linux"
            and bool(os.environ.get("HL_API_KEY")) and bool(os.environ.get("HL_ACCOUNT")))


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


def _pos(info, user: str, coin: str) -> Dict:
    """Raises on API failure (caller must treat that as 'unknown')."""
    st = info.user_state(user, dex=_dex(coin))
    for p in st["assetPositions"]:
        if p["position"]["coin"] == coin:
            return p["position"]
    return {"szi": "0"}


def _open_copies() -> List[Dict]:
    j = _read()
    closed = {r["copy_id"] for r in j if r["event"] == "CLOSED"}
    return [r for r in j if r["event"] == "OPEN" and r["copy_id"] not in closed]


def _filled(resp) -> Optional[Dict]:
    try:
        return resp["response"]["data"]["statuses"][0].get("filled")
    except Exception:
        return None


def _pnl(info, account: str, coin: str, since_ms: int) -> float:
    fills = info.user_fills_by_time(account, since_ms)
    return round(sum(float(f["closedPnl"]) - float(f["fee"]) for f in fills if f["coin"] == coin), 4)


def open_copy(target_user: str, target_coin: str, our_coin: str, margin_usd: float, lev: int) -> Dict:
    """One-off, run by hand after Joris approves. Direction = the target's current side."""
    if not enabled():
        raise SystemExit("HL_COPY_LIVE not enabled")
    if margin_usd > MAX_MARGIN_USD or lev > MAX_LEV:
        raise SystemExit(f"cap: margin <= ${MAX_MARGIN_USD}, leverage <= {MAX_LEV}")
    if any(c["our_coin"] == our_coin for c in _open_copies()):
        raise SystemExit(f"already an open copy on {our_coin}")
    info, ex = _clients()
    account = os.environ["HL_ACCOUNT"]
    if float(_pos(info, account, our_coin)["szi"]) != 0:
        raise SystemExit(f"account already has a {our_coin} position")
    t = float(_pos(info, target_user, target_coin)["szi"])
    if t == 0:
        raise SystemExit("target has no position to follow")
    side = "long" if t > 0 else "short"
    r = ex.update_leverage(lev, our_coin, is_cross=False)
    if r.get("status") != "ok":
        raise SystemExit(f"leverage not set: {r}")
    mid = float(info.all_mids(dex=_dex(our_coin))[our_coin])
    d = info.asset_to_sz_decimals[info.name_to_asset(our_coin)]
    sz = round(margin_usd * lev / mid, d)
    while sz * mid < 10.2:
        sz = round(sz + 10 ** -d, d)
    copy_id = f"{target_user[:10]}:{our_coin}:{int(time.time())}"
    entry_ms = int(time.time() * 1000)
    _append({"event": "ATTEMPT", "ts": _now(), "copy_id": copy_id})
    try:
        resp = ex.market_open(our_coin, side == "long", sz, None, SLIPPAGE)
        f = _filled(resp)
    except Exception as e:  # timeout: the order may still have filled -> look, never leave it untracked
        resp, f = str(e), None
        p = _pos(info, account, our_coin)
        if float(p["szi"]) != 0:
            f = {"totalSz": abs(float(p["szi"])), "avgPx": p["entryPx"]}
    if not f:
        rec = {"event": "ERROR", "ts": _now(), "copy_id": copy_id, "reason": f"not filled: {str(resp)[:300]}"}
        _append(rec)
        return rec
    rec = {"event": "OPEN", "ts": _now(), "copy_id": copy_id, "entry_ms": entry_ms,
           "target_user": target_user, "target_coin": target_coin, "target_szi": t,
           "our_coin": our_coin, "side": side, "sz": float(f["totalSz"]), "entry_px": float(f["avgPx"]),
           "mid": mid, "lev": lev, "margin_usd": margin_usd}
    _append(rec)
    return rec


def _msg(r: Dict) -> str:
    link = f"<a href=\"https://app.hyperliquid.xyz/trade/{r['our_coin']}\">{r['our_coin']}</a>"
    if r["event"] == "OPEN":
        return (f"🧭 <b>Volg-trade geopend</b>: {r['side'].upper()} {link} {r['sz']} @ {r['entry_px']} "
                f"({r['lev']}x isolated, ${r['margin_usd']} inzet). Sluit zodra de gevolgde wallet sluit.")
    return (f"🧭 <b>Volg-trade gesloten</b>: {r['side'].upper()} {link} — {r['reason']}\n"
            f"Netto ${r['pnl_usd']:+.2f} (exit @ {r.get('exit_px')})")


async def _tg(text: str):
    try:
        from .integrations import send_telegram
        await send_telegram(text, disable_web_page_preview=True)
    except Exception as e:
        logger.warning(f"hl_copy: telegram failed: {e}")


def _step() -> List[Dict]:
    out = []
    copies = _open_copies()
    if not copies or not enabled():
        return out
    info, ex = _clients()
    account = os.environ["HL_ACCOUNT"]
    for c in copies:
        cid = c["copy_id"]
        ours = float(_pos(info, account, c["our_coin"])["szi"])
        if ours == 0:  # liquidated or closed elsewhere
            rec = {"event": "CLOSED", "ts": _now(), "copy_id": cid, "reason": "positie weg (liquidatie of handmatig)",
                   "pnl_usd": _pnl(info, account, c["our_coin"], c["entry_ms"]), **{k: c[k] for k in ("our_coin", "side")}}
            _append(rec); out.append(rec)
            continue
        t = float(_pos(info, c["target_user"], c["target_coin"])["szi"])
        same = t != 0 and (t > 0) == (c["side"] == "long")
        if same:
            _miss[cid] = 0
            continue
        _miss[cid] = _miss.get(cid, 0) + 1
        if _miss[cid] < CONFIRM_READS:
            continue
        px = float(info.all_mids(dex=_dex(c["our_coin"]))[c["our_coin"]])
        ex.market_close(c["our_coin"], abs(ours), None, EXIT_SLIPPAGE)
        left = float(_pos(info, account, c["our_coin"])["szi"])
        if left != 0:
            if time.time() - _alerted.get(cid, 0) > 3600:
                _alerted[cid] = time.time()
                out.append({"event": "WARN", "text": f"⚠️ Volg-trade {c['our_coin']}: sluiten lukt niet, nog {left} open (nieuwe poging elke 2 min)"})
            continue
        rec = {"event": "CLOSED", "ts": _now(), "copy_id": cid,
               "reason": "gevolgde wallet heeft gesloten" if t == 0 else "gevolgde wallet draaide om",
               "target_szi": t, "exit_px": px, "pnl_usd": _pnl(info, account, c["our_coin"], c["entry_ms"]),
               **{k: c[k] for k in ("our_coin", "side")}}
        _append(rec); out.append(rec)
    return out


async def run_cycle():
    """Scheduler job, every 2 minutes."""
    try:
        recs = await asyncio.to_thread(_step)
    except Exception as e:  # API failure = unknown state: do nothing, try again next cycle
        logger.warning(f"hl_copy: cycle failed: {str(e)[:300]}")
        return
    for r in recs:
        await _tg(r["text"] if r["event"] == "WARN" else _msg(r))


def get_status() -> Dict:
    j = _read()
    return {"enabled": enabled(), "open": _open_copies(),
            "closed": [r for r in j if r["event"] == "CLOSED"]}


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "open":
        _, _, user, tcoin, ocoin, margin, lev = sys.argv
        rec = open_copy(user, tcoin, ocoin, float(margin), int(lev))
        print(json.dumps(rec))
        if rec["event"] == "OPEN":
            asyncio.run(_tg(_msg(rec)))
    else:
        print(json.dumps(get_status(), indent=1))
