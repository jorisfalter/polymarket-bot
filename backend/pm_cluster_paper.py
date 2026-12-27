"""Follow the Polymarket cluster alarms on paper: PAPER only (no orders, no Telegram).

Joris 2026-12-27 ("ok" on: follow every cluster alarm with $100 on paper, to see whether it pays).

Rule, fixed before the first live alarm: every CLUSTER event of pm_chain_insider (also those above the
Telegram cap) -> $100, split over the outcomes the wallets bought in proportion to their dollars
(<= 35c, at most MAX_LEGS). Entry walks the real ask book at alarm time, taker fee included; what the
book cannot fill stays cash (counts as 0%). Exit: settlement, or after HOLD_D days at the real bid book.
The bid value after 24h and 72h is logged for information only. One alarm = one episode.
Late entries (> LATE_S after the alarm, e.g. container down) are skipped and journaled as MISSED.
Verdict: only Joris, not before 20 live episodes. A 10c bet that is fairly priced loses 9 out of 10
times, so a few losses or one hit prove nothing.
Journal: data/pm_cluster_paper.jsonl (ENTER / MARK / EXIT / MISSED).
"""
import asyncio
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import httpx
from loguru import logger

DATA = Path(__file__).resolve().parent.parent / "data"
J = DATA / "pm_cluster_paper.jsonl"
FLAGS = DATA / "pm_insider.jsonl"
GAMMA = "https://gamma-api.polymarket.com/markets"
CLOB = "https://clob.polymarket.com"
STAKE = 100.0
MAX_LEGS = 6
MAX_PX = 0.35          # same ceiling as the alarm; do not chase above it
HOLD_D = 30
LATE_S = 3600
MARKS_H = (24, 72)
_lock = asyncio.Lock()


def _rows(p: Path) -> List[Dict]:
    out = []
    for l in p.read_text().splitlines() if p.exists() else []:
        try:
            out.append(json.loads(l))
        except ValueError:
            pass
    return out


def _append(r: Dict):
    with J.open("a") as f:
        f.write(json.dumps({**r, "ts": datetime.now(timezone.utc).isoformat()}) + "\n")


def _fee(shares: float, px: float, sched: Optional[Dict]) -> float:
    if not sched or not sched.get("rate"):
        return 0.0
    return shares * sched["rate"] * (px * (1 - px)) ** sched.get("exponent", 1)


def buy(asks: List[Tuple[float, float]], usd: float, sched: Optional[Dict], cap: float = MAX_PX) -> Tuple[float, float]:
    """(shares, dollars spent incl. fee) walking the asks from the best price up to cap."""
    sh = spent = 0.0
    for px, size in sorted(asks):
        left = usd - spent
        if px > cap or left < 0.01:
            break
        n = min(size, left / (px + _fee(1, px, sched)))
        sh += n
        spent += n * px + _fee(n, px, sched)
    return sh, spent


def sell(bids: List[Tuple[float, float]], shares: float, sched: Optional[Dict]) -> float:
    """Dollars received after fee walking the bids; what the book cannot take is worth 0."""
    got = 0.0
    for px, size in sorted(bids, reverse=True):
        if shares <= 0:
            break
        n = min(size, shares)
        got += n * px - _fee(n, px, sched)
        shares -= n
    return got


async def _get(c: httpx.AsyncClient, url: str, params: Dict):
    r = await c.get(url, params=params)
    r.raise_for_status()
    return r.json()


async def _book(c: httpx.AsyncClient, tok: str) -> Dict[str, List[Tuple[float, float]]]:
    b = await _get(c, f"{CLOB}/book", {"token_id": tok})
    return {s: [(float(x["price"]), float(x["size"])) for x in b.get(s, [])] for s in ("bids", "asks")}


async def _market(c: httpx.AsyncClient, tok: str) -> Optional[Dict]:
    """{"fee": schedule, "payout": settlement value of this token or None while not settled}"""
    for extra in ({}, {"closed": "true"}):
        for m in await _get(c, GAMMA, {"clob_token_ids": tok, **extra}):
            toks = json.loads(m.get("clobTokenIds") or "[]")
            px = json.loads(m.get("outcomePrices") or "[]")
            if tok not in toks:
                continue
            pay = None
            if m.get("closed") and len(px) == len(toks):
                v = float(px[toks.index(tok)])
                if m.get("umaResolutionStatus") == "resolved" or v in (0.0, 1.0):   # some markets settle without UMA
                    pay = v
            return {"fee": m.get("feeSchedule") if m.get("feesEnabled") else None, "payout": pay}
    return None


def pick_legs(tokens: Dict[str, Dict]) -> List[Dict]:
    """tokens: tok -> {"q", "usd"} (net dollars of all wallets). Stake split by their dollars."""
    top = sorted(((t, v) for t, v in tokens.items() if v["usd"] > 0), key=lambda z: -z[1]["usd"])[:MAX_LEGS]
    tot = sum(v["usd"] for _, v in top)
    return [{"tok": t, "q": v["q"], "stake": STAKE * v["usd"] / tot} for t, v in top]


async def enter(cl: Dict):
    """Paper entry for one CLUSTER record; safe to call twice."""
    async with _lock:
        if any(r["event"] in ("ENTER", "MISSED") and r["id"] == cl["ts"] for r in _rows(J)):
            return
        base = {"id": cl["ts"], "theme": cl["theme"], "origin": "live"}
        if time.time() - cl["t"] > LATE_S:
            _append({"event": "MISSED", **base})
            return
        legs = pick_legs(cl.get("tokens") or {})
        async with httpx.AsyncClient(timeout=20) as c:
            for g in legs:
                m = await _market(c, g["tok"])
                if not m:
                    raise RuntimeError(f"market not found for {g['q'][:60]}")
                g["fee"] = m["fee"]
                sh, spent = buy((await _book(c, g["tok"]))["asks"], g["stake"], m["fee"])
                g.update(stake=round(g["stake"], 2), shares=round(sh, 4), spent=round(spent, 4),
                         px=round(spent / sh, 4) if sh else None)
        _append({"event": "ENTER", **base, "t": time.time(), "legs": legs,
                 "spent": round(sum(g["spent"] for g in legs), 2)})
        logger.info(f"pm_cluster_paper: {cl['theme']} ${sum(g['spent'] for g in legs):.0f} in {len(legs)} legs")


async def _value(c: httpx.AsyncClient, e: Dict) -> Tuple[float, bool]:
    """(dollars if closed now, all legs settled?)"""
    tot, settled = 0.0, True
    for g in e["legs"]:
        if not g["shares"]:
            continue
        m = await _market(c, g["tok"])
        if m and m["payout"] is not None:
            tot += g["shares"] * m["payout"]
            continue
        settled = False
        try:
            tot += sell((await _book(c, g["tok"]))["bids"], g["shares"], g.get("fee"))
        except httpx.HTTPStatusError as x:
            if x.response.status_code == 404:   # trading stopped, settlement pending: wait
                raise RuntimeError(f"no book yet/anymore for {g['q'][:60]}")
            raise
    return tot, settled


async def run_cycle():
    """Every 15 min: retry missed entries, log 24h/72h values, close on settlement or after HOLD_D days."""
    for cl in [r for r in _rows(FLAGS) if r.get("event") == "CLUSTER" and r.get("tokens")]:
        try:
            await enter(cl)
        except Exception as x:
            logger.warning(f"pm_cluster_paper: entry failed: {str(x)[:200]}")
    rows = _rows(J)
    closed = {r["id"] for r in rows if r["event"] == "EXIT"}
    marked = {(r["id"], r["h"]) for r in rows if r["event"] == "MARK"}
    async with httpx.AsyncClient(timeout=20) as c:
        for e in [r for r in rows if r["event"] == "ENTER" and r["id"] not in closed]:
            try:
                age_h = (time.time() - e["t"]) / 3600
                val, settled = await _value(c, e)
                pnl = {"value": round(val, 2), "pnl_usd": round(val - e["spent"], 2)}
                for h in MARKS_H:
                    if e["origin"] == "live" and h <= age_h < h + 6 and (e["id"], h) not in marked:
                        _append({"event": "MARK", "id": e["id"], "h": h, **pnl})
                if settled or age_h >= HOLD_D * 24:
                    _append({"event": "EXIT", "id": e["id"], "theme": e["theme"], "origin": e["origin"],
                             "spent": e["spent"], "why": "settled" if settled else f"{HOLD_D}d", **pnl})
            except Exception as x:
                logger.warning(f"pm_cluster_paper: {e['theme']} valuation failed: {str(x)[:200]}")


def get_status() -> Dict:
    rows = _rows(J)
    ex = [r for r in rows if r["event"] == "EXIT"]
    done = {r["id"] for r in ex}
    out = {"open": [r for r in rows if r["event"] == "ENTER" and r["id"] not in done],
           "missed": sum(r["event"] == "MISSED" for r in rows), "marks": [r for r in rows if r["event"] == "MARK"]}
    for o in ("live", "backfill"):
        x = [r for r in ex if r["origin"] == o]
        out[o] = {"n": len(x), "won": sum(r["pnl_usd"] > 0 for r in x),
                  "pnl_usd": round(sum(r["pnl_usd"] for r in x), 2), "exits": x}
    return out


def weekly_line() -> str:
    st = get_status()
    lv, op = st["live"], [r for r in st["open"] if r["origin"] == "live"]
    t = f"• Clusteralarmen volgen (papier, $100 per alarm): {lv['n']}/20 afgerekend"
    if lv["n"]:
        t += f", {lv['won']} met winst, samen {'-' if lv['pnl_usd'] < 0 else '+'}${abs(lv['pnl_usd']):,.0f}"
    t += f"; {len(op)} open"
    if op:
        t += " (" + ", ".join(r["theme"] for r in op[:3]) + ")"
    return t
