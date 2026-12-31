"""Follow big bets by brand-new Polymarket accounts on paper: PAPER only (no orders, no Telegram).

Joris 2026-12-31 ("ok bouwen", after "keer op keer missen wij die insider trading signalen").

Rule, fixed before the first live signal: an account at most 1 day old puts >= $5,000 within 6h on one
outcome at an average price <= 35c (no sports, crypto, weather, elections) -> $100 on the same outcome,
walking the real ask book, taker fee included. Same as the backtest: hold until settlement, no stop, and
the entry is not capped at 35c (only at MAX_ENTRY). Value after 24h and 72h is for information only.
The detector (pm_chain_insider._big_fresh) writes the FRESH_BIG records this lane follows.
Backtest 2026 (scripts/pm_surge_bt/): 251 signals in 47 events, +38% per event, +4% without the best event.
Bets on the same event are ONE bet: judge per event (n >= 20 settled events), and only Joris decides.
Journal: data/pm_fresh_paper.jsonl (ENTER / MARK / EXIT / MISSED).
"""
import asyncio
import json
import time
from collections import defaultdict
from datetime import datetime, timezone
from typing import Dict, List

import httpx
from loguru import logger

from .pm_cluster_paper import DATA, FLAGS, _book, _market, _rows, buy, sell

J = DATA / "pm_fresh_paper.jsonl"
STAKE = 100.0
MAX_ENTRY = 0.95
LATE_S = 3600
MARKS_H = (24, 72)
_lock = asyncio.Lock()


def _append(r: Dict):
    with J.open("a") as f:
        f.write(json.dumps({**r, "ts": datetime.now(timezone.utc).isoformat()}) + "\n")


async def enter(s: Dict):
    """Paper entry for one FRESH_BIG record; safe to call twice."""
    async with _lock:
        if any(r["event"] in ("ENTER", "MISSED") and r["id"] == s["ts"] for r in _rows(J)):
            return
        base = {"id": s["ts"], "ev": s["event_slug"] or s["condition_id"], "tok": s["tok"], "q": s["question"],
                "outcome": s["outcome"], "user": s["user"], "their_usd": s["usd"], "their_px": s["avg_px"]}
        if time.time() - s["t"] > LATE_S:
            _append({"event": "MISSED", "why": "late", **base})
            return
        async with httpx.AsyncClient(timeout=20) as c:
            m = await _market(c, s["tok"])
            if not m:
                raise RuntimeError("market not found")
            if m["payout"] is not None:
                _append({"event": "MISSED", "why": "settled", **base})
                return
            sh, spent = buy((await _book(c, s["tok"]))["asks"], STAKE, m["fee"], MAX_ENTRY)
        if not sh:
            _append({"event": "MISSED", "why": "no asks", **base})
            return
        _append({"event": "ENTER", **base, "t": time.time(), "fee": m["fee"], "shares": round(sh, 4),
                 "spent": round(spent, 2), "px": round(spent / sh, 4)})
        logger.info(f"pm_fresh_paper: ${spent:.0f} {s['outcome']} @ {spent / sh:.3f} {s['question'][:60]}")


async def run_cycle():
    """Every 15 min: retry missed entries, log 24h/72h values, close on settlement."""
    for s in [r for r in _rows(FLAGS) if r.get("event") == "FRESH_BIG"]:
        try:
            await enter(s)
        except Exception as x:
            logger.warning(f"pm_fresh_paper: entry failed: {str(x)[:200]}")
    rows = _rows(J)
    closed = {r["id"] for r in rows if r["event"] == "EXIT"}
    marked = {(r["id"], r["h"]) for r in rows if r["event"] == "MARK"}
    async with httpx.AsyncClient(timeout=20) as c:
        for e in [r for r in rows if r["event"] == "ENTER" and r["id"] not in closed]:
            try:
                m = await _market(c, e["tok"])
                if m and m["payout"] is not None:
                    val = e["shares"] * m["payout"]
                    _append({"event": "EXIT", "id": e["id"], "ev": e["ev"], "q": e["q"], "outcome": e["outcome"],
                             "spent": e["spent"], "value": round(val, 2), "pnl_usd": round(val - e["spent"], 2)})
                    continue
                age_h = (time.time() - e["t"]) / 3600
                for h in MARKS_H:
                    if h <= age_h < h + 6 and (e["id"], h) not in marked:
                        val = sell((await _book(c, e["tok"]))["bids"], e["shares"], e.get("fee"))
                        _append({"event": "MARK", "id": e["id"], "h": h, "value": round(val, 2),
                                 "pnl_usd": round(val - e["spent"], 2)})
            except Exception as x:
                logger.warning(f"pm_fresh_paper: valuation failed for {e['q'][:60]}: {str(x)[:200]}")


def per_event(exits: List[Dict]) -> List[float]:
    """Average return (%) of the settled bets of each event."""
    g = defaultdict(list)
    for r in exits:
        g[r["ev"]].append(100 * r["pnl_usd"] / r["spent"])
    return [sum(v) / len(v) for v in g.values()]


def get_status() -> Dict:
    rows = _rows(J)
    ex = [r for r in rows if r["event"] == "EXIT"]
    done = {r["id"] for r in ex}
    ev = per_event(ex)
    return {"open": [r for r in rows if r["event"] == "ENTER" and r["id"] not in done],
            "missed": sum(r["event"] == "MISSED" for r in rows), "marks": [r for r in rows if r["event"] == "MARK"],
            "bets": len(ex), "won": sum(r["pnl_usd"] > 0 for r in ex), "pnl_usd": round(sum(r["pnl_usd"] for r in ex), 2),
            "events": len(ev), "event_avg_pct": round(sum(ev) / len(ev), 1) if ev else None,
            "event_avg_pct_without_best": round((sum(ev) - max(ev)) / (len(ev) - 1), 1) if len(ev) > 1 else None,
            "exits": ex}


def weekly_line() -> str:
    st = get_status()
    t = f"• Grote gok van gloednieuw account volgen (papier, $100): {st['events']}/20 gebeurtenissen afgerekend"
    if st["bets"]:
        t += (f", {st['won']}/{st['bets']} gokken gewonnen, samen {'-' if st['pnl_usd'] < 0 else '+'}"
              f"${abs(st['pnl_usd']):,.0f}")
    return t + f"; {len(st['open'])} open"
