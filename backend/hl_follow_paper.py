"""Follow the HL insider flags on paper: PAPER only (no orders, no Telegram).

Joris 2026-12-18 ("we moeten actiever naar insider trades op HL zoeken" -> "ok doen").
Flags that passed the Telegram filter (fresh wallet, deposit >= $50k, <= 5x, no pair trade) did
+3.8% in the wallet's direction after 72h, 74% right, t=2.5 (n=27, 30/11-15/12), but that is ~15
independent episodes (one $5M wallet shorted an AI basket = 5 flags; EWY 3 flags in one move).
Flags with > 3x leverage: +0.1%. This lane measures whether *following* pays after costs.

Rule: every Telegram-sent flag -> paper position in the flag's direction at the flag price, $1,000
notional, exit at the mark 72h later. Costs: 0.1% per side + the coin's actual hourly funding over
the hold. One paper position per wallet+coin. Flags sent before this lane existed are added once
as BACKFILL (exit = the logged 72h outcome price), so the live count starts with a history.
Promotion to real money: only Joris, and not before ~20 independent live episodes.
Journal: data/hl_follow_paper.jsonl (ENTER / EXIT).
"""
import json
import statistics as S
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

import httpx
from loguru import logger

DATA = Path(__file__).resolve().parent.parent / "data"
J = DATA / "hl_follow_paper.jsonl"
FLAGS = DATA / "hl_insider.jsonl"
HL = "https://api.hyperliquid.xyz/info"
HOLD_H = 72
NOTIONAL = 1000.0
FEE_SIDE = 0.001
LIVE_FROM = "2026-12-18T09:00"   # flags after this are live entries, earlier ones backfill


def _rows(p: Path) -> List[Dict]:
    if not p.exists():
        return []
    out = []
    for l in p.read_text().splitlines():
        try:
            out.append(json.loads(l))
        except Exception:
            pass
    return out


def _append(r: Dict):
    with J.open("a") as f:
        f.write(json.dumps(r) + "\n")


def _ms(iso: str) -> int:
    return int(datetime.fromisoformat(iso).timestamp() * 1000)


def _funding_pct(c: httpx.Client, coin: str, t0: int, t1: int) -> float:
    """Sum of hourly funding rates over [t0, t1] in % (positive = longs paid)."""
    tot, start = 0.0, t0
    while start < t1:
        r = c.post(HL, json={"type": "fundingHistory", "coin": coin, "startTime": start, "endTime": t1}).json()
        if not r:
            break
        tot += sum(float(x["fundingRate"]) for x in r)
        start = r[-1]["time"] + 1
        if len(r) < 500:
            break
    return tot * 100


def _marks(c: httpx.Client) -> Dict[str, float]:
    out = {}
    dexes = [""] + [d["name"] for d in c.post(HL, json={"type": "perpDexs"}).json() if d]
    for d in dexes:
        try:
            m, ctx = c.post(HL, json={"type": "metaAndAssetCtxs", **({"dex": d} if d else {})}).json()
            for a, x in zip(m["universe"], ctx):
                if x.get("markPx"):
                    out[a["name"]] = float(x["markPx"])
        except Exception as e:
            logger.debug(f"hl_follow: marks {d} failed: {e}")
    return out


def _result(side: str, entry: float, exit_px: float, funding_pct: float) -> Dict:
    sign = 1 if side == "long" else -1
    gross = sign * (exit_px / entry - 1) * 100
    fund = -sign * funding_pct          # longs pay positive funding, shorts receive it
    net = gross + fund - 2 * FEE_SIDE * 100
    return {"gross_pct": round(gross, 2), "funding_pct": round(fund, 2), "net_pct": round(net, 2),
            "pnl_usd": round(NOTIONAL * net / 100, 2)}


def _score(f: Dict, journal: List[Dict]):
    if f.get("confidence"):
        return f["confidence"]["score"]
    try:   # flags from before 18/12: same score, computed afterwards from the journal
        from .hl_insider import _confidence
        return _confidence(f, journal)["score"]
    except Exception:
        return None


def run_cycle():
    flags_rows = _rows(FLAGS)
    flags = {r["ts"]: r for r in flags_rows if r.get("event") == "FLAG"}
    sent = [r["flag_ts"] for r in flags_rows if r.get("event") == "SENT" and r["flag_ts"] in flags]
    outcome72 = {r["flag_ts"]: r for r in flags_rows if r.get("event") == "OUTCOME" and r.get("horizon_h") == HOLD_H}
    mine = _rows(J)
    entered = {r["flag_ts"] for r in mine if r["event"] == "ENTER"}
    exited = {r["id"] for r in mine if r["event"] == "EXIT"}
    keys = {(r["user"], r["coin"]) for r in mine if r["event"] == "ENTER"}
    now_ms = int(time.time() * 1000)
    with httpx.Client(timeout=20) as c:
        marks = None
        for ts in sorted(sent):
            f = flags[ts]
            if ts in entered or (f["user"], f["coin"]) in keys:
                continue
            if (f.get("hedge") or {}).get("ratio", 0) >= 0.5:
                continue
            origin = "live" if ts >= LIVE_FROM else "backfill"
            if origin == "backfill" and ts not in outcome72:
                continue   # no 72h price logged (flag too recent or before outcome tracking)
            rec = {"event": "ENTER", "id": f"{f['coin']}:{ts[:16]}", "flag_ts": ts, "origin": origin,
                   "user": f["user"], "coin": f["coin"], "side": f["side"], "entry": f["px"],
                   "flag_usd": f["position_usd"], "score": _score(f, flags_rows),
                   "ts": datetime.now(timezone.utc).isoformat()}
            _append(rec)
            mine.append(rec)
            keys.add((f["user"], f["coin"]))
            logger.info(f"hl_follow: paper {origin} {f['side']} {f['coin']} @ {f['px']}")
        for e in [r for r in mine if r["event"] == "ENTER" and r["id"] not in exited]:
            t0 = _ms(e["flag_ts"])
            t1 = t0 + HOLD_H * 3600_000
            if now_ms < t1:
                continue
            if e["origin"] == "backfill":
                exit_px = outcome72[e["flag_ts"]]["px"]
            else:
                if marks is None:
                    marks = _marks(c)
                exit_px = marks.get(e["coin"])
                if exit_px is None:
                    continue
            try:
                fund = _funding_pct(c, e["coin"], t0, t1)
            except Exception as ex:
                logger.debug(f"hl_follow: funding {e['coin']} failed: {ex}")
                fund = 0.0
            res = _result(e["side"], e["entry"], exit_px, fund)
            _append({"event": "EXIT", "id": e["id"], "origin": e["origin"], "coin": e["coin"], "side": e["side"],
                     "user": e["user"], "entry": e["entry"], "exit": exit_px, "score": e.get("score"), **res,
                     "ts": datetime.now(timezone.utc).isoformat()})
            logger.info(f"hl_follow: closed {e['id']} net {res['net_pct']:+.2f}%")


def _t(r: Dict) -> float:
    return datetime.fromisoformat(r["id"][len(r["coin"]) + 1:]).timestamp()


def _episodes(exits: List[Dict]) -> List[float]:
    """Same wallet within 24h or same coin within 72h = one episode (average)."""
    groups: List[List[Dict]] = []
    for x in sorted(exits, key=_t):
        for g in groups:
            g0 = g[0]
            if (g0["user"] == x["user"] and abs(_t(x) - _t(g0)) < 86400) or \
                    (g0["coin"] == x["coin"] and g0["side"] == x["side"] and abs(_t(x) - _t(g0)) < 3 * 86400):
                g.append(x)
                break
        else:
            groups.append([x])
    return [S.mean(r["net_pct"] for r in g) for g in groups]


def get_status() -> Dict:
    rows = _rows(J)
    exits = [r for r in rows if r["event"] == "EXIT"]
    done = {r["id"] for r in exits}
    out = {"open": [r for r in rows if r["event"] == "ENTER" and r["id"] not in done]}
    groups = {"live": lambda r: r["origin"] == "live", "backfill": lambda r: r["origin"] == "backfill",
              "score4plus": lambda r: (r.get("score") or 0) >= 4, "score0to3": lambda r: (r.get("score") or 0) < 4}
    for origin, keep in groups.items():
        ex = [r for r in exits if keep(r)]
        eps = _episodes(ex) if ex else []
        out[origin] = {"n": len(ex), "episodes": len(eps),
                       "avg_net_pct": round(S.mean(r["net_pct"] for r in ex), 2) if ex else None,
                       "avg_episode_pct": round(S.mean(eps), 2) if eps else None,
                       "win_rate": round(sum(r["net_pct"] > 0 for r in ex) / len(ex), 2) if ex else None,
                       "pnl_usd": round(sum(r["pnl_usd"] for r in ex), 2)}
    return out


def weekly_line() -> str:
    st = get_status()
    lv, bf = st["live"], st["backfill"]
    t = f"• HL-insiders volgen (papier, $1k/vlag, 72u): live {lv['n']} afgerekend"
    if lv["n"]:
        t += f" ({lv['episodes']} episodes), gem. {lv['avg_net_pct']:+.1f}% netto, {int(lv['win_rate'] * 100)}% raak"
    t += f"; {len(st['open'])} open"
    hi = st["score4plus"]
    if hi["n"]:
        t += f"; score ≥4: {hi['avg_episode_pct']:+.1f}% per episode (n={hi['episodes']})"
    if bf["n"]:
        t += f" (terugblik 30/11-15/12: {bf['avg_episode_pct']:+.1f}% per episode, n={bf['episodes']})"
    return t


if __name__ == "__main__":
    run_cycle()
    print(json.dumps(get_status(), indent=1, default=str))
