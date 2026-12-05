"""High-funding short basket on Hyperliquid stock perps: PAPER only (no orders).

Joris 2026-12-05 ("ok bouwen maar"). Research: docs/research/hl-short-friction.md. Backtest
(44 xyz stocks, 26 weeks): the third of stocks with the highest funding over the past 7 days did
-2.1%/week vs xyz:XYZ100 the week after; short + funding earned +2.4%/week, but per-week t=1.5
(not significant) and mostly one theme (memory/chips). This lane tests it forward.

Every Monday 00:10 UTC: close last week's basket, open a new one.
- Universe: the 45 most traded xyz: stocks (no commodities, FX, indexes, pre-IPO).
- Signal: mean hourly funding over the last 7 days (needs >= 100 hours of data).
- Basket: top third by signal, equal weight, short; hedge = long xyz:XYZ100 of the same notional.
- Result per coin = -(coin return - XYZ100 return) + funding received by the short.
Journal: data/funding_short.jsonl (ENTER / EXIT). Promotion only after >= 20 weeks, by Joris.
"""
import json
import statistics as S
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

import httpx
from loguru import logger

J = Path(__file__).resolve().parent.parent / "data" / "funding_short.jsonl"
API = "https://api.hyperliquid.xyz/info"
BENCH = "xyz:XYZ100"
N_UNIVERSE = 45
SKIP = {"GOLD", "SILVER", "CL", "BRENTOIL", "NATGAS", "COPPER", "PLATINUM", "PALLADIUM", "EUR", "JPY",
        "GBP", "CNH", "XYZ100", "SP500", "DXY", "URANIUM", "CORN", "WHEAT", "SOYBEAN", "COFFEE", "COCOA",
        "SUGAR", "US10Y", "VIX", "ANT", "SPCX", "OPENAI"}
WEEK_MS = 7 * 86400_000


def _post(c: httpx.Client, body: Dict):
    for i in range(5):
        r = c.post(API, json=body)
        if r.status_code != 429:
            r.raise_for_status()
            return r.json()
        time.sleep(15 * (i + 1))  # shares the IP with the live bots: back off, never hammer
    raise RuntimeError("hyperliquid 429")


def _read() -> List[Dict]:
    try:
        return [json.loads(l) for l in J.read_text().splitlines() if l.strip()]
    except FileNotFoundError:
        return []


def _append(rec: Dict):
    rec["ts"] = datetime.now(timezone.utc).isoformat()
    with J.open("a") as f:
        f.write(json.dumps(rec) + "\n")


def _funding_sum(c, coin: str, start_ms: int, end_ms: int) -> List[float]:
    out, t = [], start_ms
    while t < end_ms:
        fh = _post(c, {"type": "fundingHistory", "coin": coin, "startTime": t, "endTime": end_ms})
        time.sleep(1.5)
        if not fh:
            break
        out += [float(x["fundingRate"]) for x in fh]
        if len(fh) < 500:
            break
        t = fh[-1]["time"] + 1
    return out


def _close(c, basket: Dict, now_ms: int):
    mids = _post(c, {"type": "allMids", "dex": "xyz"})
    b1 = float(mids[BENCH])
    br = b1 / basket["bench_px"] - 1
    legs = []
    for leg in basket["legs"]:
        px = float(mids.get(leg["coin"], 0) or 0)
        if not px:
            continue
        fund = sum(_funding_sum(c, leg["coin"], basket["entry_ms"], now_ms))
        ret = px / leg["px"] - 1
        legs.append({"coin": leg["coin"], "ret_pct": round(ret * 100, 2), "funding_pct": round(fund * 100, 3),
                     "pnl_pct": round((-(ret - br) + fund) * 100, 2)})
    pnl = S.mean(l["pnl_pct"] for l in legs) if legs else 0.0
    _append({"event": "EXIT", "week": basket["week"], "bench_ret_pct": round(br * 100, 2), "legs": legs,
             "pnl_pct": round(pnl, 2)})
    logger.info(f"funding_short EXIT week {basket['week']}: {pnl:+.2f}%")


def _open(c, now_ms: int):
    meta, ctxs = _post(c, {"type": "metaAndAssetCtxs", "dex": "xyz"})
    uni = [(u["name"], float(x["dayNtlVlm"] or 0), float(x["midPx"] or x["markPx"] or 0))
           for u, x in zip(meta["universe"], ctxs)
           if not u.get("isDelisted") and u["name"].split(":", 1)[1] not in SKIP]
    uni = sorted(uni, key=lambda u: -u[1])[:N_UNIVERSE]
    sig = []
    for coin, _, px in uni:
        f = _funding_sum(c, coin, now_ms - WEEK_MS, now_ms)
        if len(f) >= 100 and px:
            sig.append({"coin": coin, "px": px, "sig_pct_y": round(S.mean(f) * 24 * 365 * 100, 1)})
    sig.sort(key=lambda s: -s["sig_pct_y"])
    legs = sig[: len(sig) // 3]
    bench = float(_post(c, {"type": "allMids", "dex": "xyz"})[BENCH])
    week = datetime.now(timezone.utc).strftime("%G-W%V")
    _append({"event": "ENTER", "week": week, "entry_ms": now_ms, "bench_px": bench, "legs": legs,
             "n_universe": len(sig)})
    logger.info(f"funding_short ENTER {week}: {[l['coin'] for l in legs]}")


def run_weekly():
    """Synchronous; call via asyncio.to_thread. Idempotent per ISO week."""
    now_ms = int(time.time() * 1000)
    j = _read()
    week = datetime.now(timezone.utc).strftime("%G-W%V")
    exited = {r["week"] for r in j if r["event"] == "EXIT"}
    with httpx.Client(timeout=20) as c:
        for b in [r for r in j if r["event"] == "ENTER" and r["week"] not in exited]:
            if now_ms - b["entry_ms"] >= WEEK_MS - 3600_000:
                _close(c, b, now_ms)
        if not any(r["event"] == "ENTER" and r["week"] == week for r in j):
            _open(c, now_ms)


async def run_cycle():
    import asyncio
    try:
        await asyncio.to_thread(run_weekly)
    except Exception as e:
        logger.error(f"funding_short: {e}")


def weekly_lines() -> List[str]:
    j = _read()
    ex = [r for r in j if r["event"] == "EXIT"]
    op = [r for r in j if r["event"] == "ENTER" and r["week"] not in {e["week"] for e in ex}]
    out = []
    if ex:
        pn = [e["pnl_pct"] for e in ex]
        last = ex[-1]
        best = sorted(last["legs"], key=lambda l: -l["pnl_pct"])
        out.append(f"{len(ex)} weken afgerekend, gem. <b>{S.mean(pn):+.2f}%/week</b>, {sum(p > 0 for p in pn)} gewonnen "
                   f"(backtest +2,4%/week, t=1,5)")
        out.append(f"Laatste week {last['week']}: {last['pnl_pct']:+.2f}% (beste {best[0]['coin'].split(':')[1]} "
                   f"{best[0]['pnl_pct']:+.1f}%, slechtste {best[-1]['coin'].split(':')[1]} {best[-1]['pnl_pct']:+.1f}%)")
    if op:
        o = op[-1]
        out.append(f"Open ({o['week']}): short " + ", ".join(
            f"{l['coin'].split(':')[1]} ({l['sig_pct_y']:.0f}%/j)" for l in o["legs"][:8])
            + (" …" if len(o["legs"]) > 8 else ""))
    return out


if __name__ == "__main__":
    run_weekly()
    print("\n".join(weekly_lines()))
