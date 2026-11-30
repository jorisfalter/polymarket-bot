"""Daily snapshot of the most traded markets on Polymarket and Hyperliquid (log only).

Joris 2026-11-30: see shifts over time (e.g. stocks/indices via HIP-3 dexes vs crypto on
Hyperliquid). Journal: data/market_leaders.jsonl, one record per day, with deeplinks.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import httpx
from loguru import logger

JOURNAL = Path(__file__).resolve().parent.parent / "data" / "market_leaders.jsonl"
HL = "https://api.hyperliquid.xyz/info"
TOP_N = 20


async def run_daily():
    rec = {"ts": datetime.now(timezone.utc).isoformat(), "polymarket": [], "hyperliquid": []}
    async with httpx.AsyncClient(timeout=20, headers={"User-Agent": "Mozilla/5.0"}) as c:
        try:
            r = await c.get("https://gamma-api.polymarket.com/events",
                            params={"active": "true", "closed": "false", "order": "volume24hr",
                                    "ascending": "false", "limit": TOP_N})
            rec["polymarket"] = [{"title": e["title"], "vol24h": round(e.get("volume24hr") or 0),
                                  "url": f"https://polymarket.com/event/{e['slug']}"} for e in r.json()]
        except Exception as e:
            logger.warning(f"market_leaders: polymarket failed: {e}")
        try:
            dexs = [None] + [d["name"] for d in (await c.post(HL, json={"type": "perpDexs"})).json() if d]
            rows = []
            for d in dexs:
                try:
                    body = {"type": "metaAndAssetCtxs", **({"dex": d} if d else {})}
                    meta, ctx = (await c.post(HL, json=body)).json()
                    rows += [{"coin": a["name"], "vol24h": round(float(x["dayNtlVlm"])),
                              "oi_usd": round(float(x["openInterest"]) * float(x["markPx"])),
                              "px": float(x["markPx"]), "dex": d or "main",
                              "url": f"https://app.hyperliquid.xyz/trade/{a['name']}"}
                             for a, x in zip(meta["universe"], ctx)]
                except Exception:
                    continue
            rec["hyperliquid"] = sorted(rows, key=lambda r: -r["vol24h"])[:TOP_N]
            tot = sum(r["vol24h"] for r in rows) or 1
            rec["hl_share_by_dex"] = {}
            for r in rows:
                rec["hl_share_by_dex"][r["dex"]] = rec["hl_share_by_dex"].get(r["dex"], 0) + r["vol24h"]
            rec["hl_share_by_dex"] = {k: round(v / tot * 100, 1) for k, v in
                                      sorted(rec["hl_share_by_dex"].items(), key=lambda kv: -kv[1]) if v / tot > 0.001}
        except Exception as e:
            logger.warning(f"market_leaders: hyperliquid failed: {e}")
    JOURNAL.parent.mkdir(parents=True, exist_ok=True)
    with JOURNAL.open("a") as f:
        f.write(json.dumps(rec) + "\n")
    logger.info(f"market_leaders: {len(rec['polymarket'])} PM, {len(rec['hyperliquid'])} HL logged")
    return rec


if __name__ == "__main__":
    import asyncio
    out = asyncio.run(run_daily())
    print(json.dumps({"hl_share_by_dex": out.get("hl_share_by_dex"),
                      "hl_top5": [(r["coin"], r["vol24h"]) for r in out["hyperliquid"][:5]]}, indent=1))
