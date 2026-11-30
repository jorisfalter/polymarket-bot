"""OpenAI valuation: Hyperliquid perp vs Polymarket IPO brackets (daily log, no trading).

Joris 2026-11-30: watch whether the two drift apart. Not an arbitrage (different
underlying: io:OAI tracks EntropyIO's current private-valuation oracle, Polymarket pays on
the IPO price valuation), but a lasting gap of 15-20% without news is worth a look.

Polymarket rule that matters: no IPO by 2027-12-31 resolves to the LOWEST bracket (<$1T),
so P(<$1T) = P(no IPO) + P(IPO below $1T). We also log the "OpenAI IPO by ..." markets.
Journal: data/oai_valuation.jsonl (one record per day).
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

import httpx
from loguru import logger

JOURNAL = Path(__file__).resolve().parent.parent / "data" / "oai_valuation.jsonl"
GAMMA = "https://gamma-api.polymarket.com/events"
HL = "https://api.hyperliquid.xyz/info"
VAL_SLUG = "what-will-openais-ipo-valuation-be"
TIMING_SLUG = "openai-ipo-by"


def _bracket_bounds(title: str):
    nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", title)]
    if title.startswith("<"):
        return 0.0, nums[0]
    if title.endswith("+"):
        return nums[0], None
    return nums[0], nums[1]


def _mid(m: Dict) -> Optional[float]:
    try:
        b, a = float(m["bestBid"]), float(m["bestAsk"])
        return (b + a) / 2
    except Exception:
        try:
            return float(json.loads(m["outcomePrices"])[0])
        except Exception:
            return None


def _median_t(brackets: List[Dict]) -> Optional[float]:
    """Median valuation ($T) from bracket probabilities (normalised, linear inside a bracket)."""
    tot = sum(b["p"] for b in brackets)
    if not tot:
        return None
    cum = 0.0
    for b in brackets:
        p = b["p"] / tot
        if cum + p >= 0.5:
            lo, hi = b["lo"], b["hi"] if b["hi"] is not None else b["lo"] + 0.5
            return round(lo + (hi - lo) * (0.5 - cum) / p, 3)
        cum += p
    return None


async def run_daily():
    rec = {"ts": datetime.now(timezone.utc).isoformat()}
    async with httpx.AsyncClient(timeout=20) as c:
        try:
            meta, ctx = (await c.post(HL, json={"type": "metaAndAssetCtxs", "dex": "io"})).json()
            for a, x in zip(meta["universe"], ctx):
                if a["name"] == "io:OAI":
                    rec["hl_mark"], rec["hl_oracle"] = float(x["markPx"]), float(x["oraclePx"])
                    rec["hl_funding_1h"] = float(x["funding"])
                    rec["hl_day_volume"] = round(float(x["dayNtlVlm"]))
        except Exception as e:
            logger.warning(f"oai_tracker: hyperliquid failed: {e}")
        try:
            ev = (await c.get(GAMMA, params={"slug": VAL_SLUG})).json()[0]
            br = []
            for m in ev["markets"]:
                lo, hi = _bracket_bounds(m["groupItemTitle"])
                br.append({"title": m["groupItemTitle"], "lo": lo, "hi": hi, "p": _mid(m) or 0.0})
            br.sort(key=lambda b: b["lo"])
            rec["pm_brackets"] = {b["title"]: round(b["p"], 4) for b in br}
            rec["pm_median_t"] = _median_t(br)
            # conditional on an IPO happening: exclude the <$1T bracket (it holds the no-IPO mass)
            rec["pm_median_t_ex_lowest"] = _median_t(br[1:])
            tm = (await c.get(GAMMA, params={"slug": TIMING_SLUG})).json()[0]
            rec["pm_ipo_by"] = {m["question"].replace("Will OpenAI IPO by ", "").rstrip("?"): _mid(m)
                                for m in tm["markets"] if not m.get("closed")}
        except Exception as e:
            logger.warning(f"oai_tracker: polymarket failed: {e}")
    if rec.get("hl_mark") and rec.get("pm_median_t"):
        rec["gap_pct"] = round((rec["hl_mark"] / 1000 / rec["pm_median_t"] - 1) * 100, 1)
    JOURNAL.parent.mkdir(parents=True, exist_ok=True)
    with JOURNAL.open("a") as f:
        f.write(json.dumps(rec) + "\n")
    logger.info(f"oai_tracker: HL {rec.get('hl_mark')} vs PM median {rec.get('pm_median_t')}T, gap {rec.get('gap_pct')}%")
    return rec


if __name__ == "__main__":
    import asyncio
    print(json.dumps(asyncio.run(run_daily()), indent=1))
