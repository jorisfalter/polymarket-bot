"""Paper market maker on thin Hyperliquid HIP-3 markets (Joris 2026-12-26 "ok bouwen maar").

Why: in our own tape (18-25/12) makers on small HIP-3 markets kept 20-56 bps per trade five minutes later,
while the big markets gave ~0 (docs/research/relative-value-scan.md). That was estimated from trades, for the
average maker, on markets picked afterwards. This module tests it with the real order book. NO ORDERS, no Telegram.

Two variants per market, so the truth sits between them:
  front: one tick better than the best price (assumes nobody reacts by outbidding us: optimistic)
  back:  at the best price, behind everybody (pessimistic)
Both fill only when a trade prints strictly THROUGH our price, and a quote only counts 1 s after we sent it,
so a stale quote gets picked off just like a real one.

Verdict rule, fixed before the first fill: after 14 full days, continue only if front is net positive with
t >= 2 over days AND still positive without its best market AND back is not negative."""
import asyncio
import json
import math
import statistics as S
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

import httpx
from loguru import logger

DATA = Path(__file__).resolve().parent.parent / "data"
J = DATA / "mm_paper.jsonl"
STATE = DATA / "mm_paper_state.json"
HL = "https://api.hyperliquid.xyz/info"
WS = "wss://api.hyperliquid.xyz/ws"

MARKETS = ["xyz:WULF", "xyz:SMCI", "xyz:COHR", "xyz:KRE", "xyz:STX", "io:TCNT", "io:GOOGL", "io:MSFT",
           "mkts:BVIV", "para:HYPE2"]
CONTROL = "xyz:NVDA"            # liquid market: should earn ~nothing; if it does, the simulation is too kind
VARIANTS = ("front", "back")
ORDER_USD = 50.0
MAX_INV_USD = 200.0
LATENCY_MS = 1000
MIN_EDGE_BPS = 3.0              # quoted half spread must beat the maker fee by this much
MAX_HOLD_S = 4 * 3600           # inventory older than this is closed at the market, taker fee included
BOOK_STALE_S = 45               # l2Book is a ~15 s heartbeat; bbo pushes every change of the best price in between
FEED_STALE_S = 120              # no book at all for this long -> reconnect
MARKOUTS = (60, 300, 1800)
BASE_MAKER, BASE_TAKER = 1.5, 4.5   # bps, our tier (no volume discount)
TEST_DAYS = 14

_books: Dict[str, Dict] = {}
_fees: Dict[str, Dict[str, float]] = {}
_acct: Dict[str, Dict] = {}     # "variant|coin" -> account
_quotes: Dict[str, Dict[int, List]] = {}   # key -> {+1 bid / -1 ask: [[live_from_ms, px|None, remaining_sz], ...]}
_marks: List[Dict] = []
_day: Dict[str, float] = {}
_meta: Dict = {}


def _now() -> float:
    return time.time()


def _iso(t: Optional[float] = None) -> str:
    return datetime.fromtimestamp(t or _now(), timezone.utc).isoformat()


def _append(rec: Dict):
    with J.open("a") as f:
        f.write(json.dumps(rec) + "\n")


def _keys():
    return [f"{v}|{c}" for v in VARIANTS for c in MARKETS + [CONTROL]]


def _new_acct() -> Dict:
    return {"cash": 0.0, "pos": 0.0, "since": None, "fees": 0.0, "funding": 0.0, "fills": 0, "vol": 0.0, "forced": 0}


def _load():
    try:
        st = json.loads(STATE.read_text())
    except FileNotFoundError:
        st = {}
    # a corrupt state file must raise: silently starting at zero would erase losses
    _meta.update(st.get("meta") or {"started": _iso()})
    _day.update(st.get("day") or {})
    _marks.extend(m for m in st.get("marks") or [] if m["due"] > _now() - 60)
    for k in _keys():
        _acct[k] = (st.get("acct") or {}).get(k) or _new_acct()
        _quotes[k] = {1: [], -1: []}


def _save():
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps({"meta": _meta, "day": _day, "marks": _marks, "acct": _acct, "saved": _iso()}))
    tmp.replace(STATE)


def _tick(px: float) -> float:
    return 10.0 ** (math.floor(math.log10(px)) - 4)   # Hyperliquid prices have 5 significant figures


def _mid(coin: str) -> Optional[float]:
    b = _books.get(coin)
    if not b or _now() - b["at"] > BOOK_STALE_S:
        return None
    return (b["bids"][0][0] + b["asks"][0][0]) / 2


def _equity(k: str) -> Optional[float]:
    """Cash + position at the price where we could really get out (best bid for a long)."""
    a = _acct[k]
    if not a["pos"]:
        return a["cash"]
    b = _books.get(k.split("|")[1])
    if not b:
        return None
    return a["cash"] + a["pos"] * (b["bids"][0][0] if a["pos"] > 0 else b["asks"][0][0])


def _target(k: str) -> Dict[int, Optional[List]]:
    """Wanted quotes: {side: [px, size] or None}."""
    variant, coin = k.split("|")
    b = _books[coin]
    bid, ask = b["bids"][0][0], b["asks"][0][0]
    mid, tk = (bid + ask) / 2, _tick(ask)
    inv = _acct[k]["pos"] * mid
    out: Dict[int, Optional[List]] = {}
    for side in (1, -1):
        px = bid if side > 0 else ask
        if variant == "front":
            px += side * tk
        reducing = inv * side < 0
        edge = (mid - px) * side / mid * 1e4 - _fees[coin]["maker"]
        room = MAX_INV_USD - inv * side
        # opening needs a real edge; getting rid of inventory only needs a price on our side of the mid
        if edge < (-_fees[coin]["maker"] if reducing or coin == CONTROL else MIN_EDGE_BPS) or room < 10:
            out[side] = None
        else:
            usd = min(ORDER_USD, room)
            if reducing:
                usd = min(usd, abs(inv)) if abs(inv) >= 10 else abs(inv)
            out[side] = [round(px, 10), usd / px]
    return out


def _requote(k: str, now_ms: float):
    for side, want in _target(k).items():
        q = _quotes[k][side]
        cur = q[-1] if q else None
        px = want[0] if want else None
        if (cur[1] if cur else None) == px and (px is None or cur[2] > 0):
            continue
        q.append([now_ms + LATENCY_MS, px, want[1] if want else 0.0])
        # keep the quote that is live now plus everything still in flight
        live = [i for i, x in enumerate(q) if x[0] <= now_ms]
        if live:
            del q[:live[-1]]


def _book_fill(k: str, side: int, px: float, sz: float, t_ms: float, kind: str):
    """side +1 = we buy. Fee, cash and inventory; also journals the fill."""
    coin = k.split("|")[1]
    a = _acct[k]
    fee = px * sz * _fees[coin]["taker" if kind == "forced" else "maker"] / 1e4
    old = a["pos"]
    a["cash"] -= side * px * sz + fee
    a["pos"] = 0.0 if abs(old + side * sz) * px < 0.01 else old + side * sz
    a["fees"] += fee
    a["vol"] += px * sz
    a["fills"] += 1
    if kind == "forced":
        a["forced"] += 1
    if not a["pos"]:
        a["since"] = None
    elif not old or old * a["pos"] < 0:
        a["since"] = t_ms / 1000
    mid = _mid(coin)
    rec = {"event": "FILL", "ts": _iso(t_ms / 1000), "k": k, "side": side, "px": px, "usd": round(px * sz, 2),
           "mid": mid, "fee": round(fee, 5), "pos_usd": round(a["pos"] * px, 2), "kind": kind}
    _append(rec)
    if kind != "forced":
        for h in MARKOUTS:
            _marks.append({"due": t_ms / 1000 + h, "h": h, "k": k, "side": side, "px": px, "usd": rec["usd"], "ts": rec["ts"]})


def on_trade(t: Dict):
    coin, px, sz, t_ms = t["coin"], float(t["px"]), float(t["sz"]), float(t["time"])
    our_side = -1 if t["side"] == "B" else 1     # a taker buy hits our ask
    for v in VARIANTS:
        k = f"{v}|{coin}"
        if k not in _quotes:
            continue
        live = None
        for q in _quotes[k][our_side]:
            if q[0] <= t_ms:
                live = q
        if not live or live[1] is None or live[2] <= 0:
            continue
        if (live[1] - px) * our_side <= 1e-12:    # must trade strictly through us
            continue
        fill = min(live[2], sz)
        live[2] -= fill
        if live[2] * px < 0.01:
            live[2] = 0.0
        _book_fill(k, our_side, live[1], fill, t_ms, "maker")


def on_book(d: Dict):
    bids, asks = ([(float(x["px"]), float(x["sz"])) for x in side] for side in d["levels"])
    coin = d["coin"]
    if not bids or not asks:
        _books.pop(coin, None)
        _pull(coin)
        return
    _books[coin] = {"bids": bids, "asks": asks, "at": _now()}
    now_ms = _now() * 1000
    for v in VARIANTS:
        k = f"{v}|{coin}"
        if k in _quotes:
            _requote(k, now_ms)


def on_bbo(d: Dict):
    """Best prices, pushed on every change. Depth behind them comes from the last l2Book."""
    b, (bid, ask) = _books.get(d["coin"]), d["bbo"]
    if not b or not bid or not ask:
        if b:
            on_book({"coin": d["coin"], "levels": [[], []]})
        return
    top = [(float(x["px"]), float(x["sz"])) for x in (bid, ask)]
    on_book({"coin": d["coin"], "levels": [
        [{"px": p, "sz": z} for p, z in [top[0]] + [x for x in b["bids"] if x[0] < top[0][0]]],
        [{"px": p, "sz": z} for p, z in [top[1]] + [x for x in b["asks"] if x[0] > top[1][0]]]]})


def _pull(coin: Optional[str] = None):
    """Cancel paper quotes (feed lost or one-sided book)."""
    for k in _quotes:
        if coin is None or k.endswith("|" + coin):
            _quotes[k] = {1: [], -1: []}


def _force_exit(k: str):
    a, b = _acct[k], _books.get(k.split("|")[1])
    if not b or _now() - b["at"] > BOOK_STALE_S:
        return
    left, side = abs(a["pos"]), -1 if a["pos"] > 0 else 1
    got, cost = 0.0, 0.0
    for px, sz in (b["bids"] if side < 0 else b["asks"]):
        q = min(left - got, sz)
        got += q
        cost += q * px
        if left - got < 1e-12:
            break
    if got > 0:   # whatever the book cannot take stays open and is retried next tick
        _book_fill(k, side, cost / got, got, _now() * 1000, "forced")


def _housekeeping():
    now = _now()
    for k, a in _acct.items():
        if a["pos"] and a["since"] and now - a["since"] > MAX_HOLD_S:
            _force_exit(k)
    keep = []
    for m in _marks:
        if m["due"] > now:
            keep.append(m)
            continue
        mid = _mid(m["k"].split("|")[1])
        if mid is None:
            if now - m["due"] < 60:
                keep.append(m)     # wait for a fresh book, at most a minute
            continue
        _append({"event": "MARK", "k": m["k"], "fill_ts": m["ts"], "h": m["h"], "usd": m["usd"],
                 "bps": round((mid / m["px"] - 1) * m["side"] * 1e4, 2)})
    _marks[:] = keep
    today = _iso()[:10]
    if _meta.get("day") != today:
        eq = {k: _equity(k) for k in _acct}
        if any(e is None for e in eq.values()):
            return      # right after a restart: wait until every open position has a price
        if _meta.get("day"):
            _append({"event": "DAY", "date": _meta["day"], "partial": _meta.get("partial", False),
                     "pnl": {k: round(e - _day.get(k, 0.0), 4) for k, e in eq.items()},
                     "uptime_s": round(_meta.get("up", 0)), "ts": _iso()})
        _meta["partial"] = _meta.get("day") is None     # the first day starts halfway
        _meta["day"], _meta["up"] = today, 0
        _day.update(eq)


async def _load_fees(c: httpx.AsyncClient):
    for name in {m.split(":")[0] for m in MARKETS + [CONTROL]}:
        for u in (await c.post(HL, json={"type": "meta", "dex": name})).json()["universe"]:
            if u["name"] in MARKETS or u["name"] == CONTROL:
                scale = float(u.get("deployerFeeScale", 1))
                g = (scale + 1 if scale < 1 else scale * 2) * (0.1 if u.get("growthMode") == "enabled" else 1)
                _fees[u["name"]] = {"maker": BASE_MAKER * g, "taker": BASE_TAKER * g}
    missing = [m for m in MARKETS + [CONTROL] if m not in _fees]
    if missing:
        raise RuntimeError(f"markets not found: {missing}")


async def _funding(c: httpx.AsyncClient):
    """Once an hour: longs pay the rate on their position, shorts receive it."""
    for name in {m.split(":")[0] for m in MARKETS + [CONTROL]}:
        meta, ctx = (await c.post(HL, json={"type": "metaAndAssetCtxs", "dex": name})).json()
        for u, x in zip(meta["universe"], ctx):
            for v in VARIANTS:
                a = _acct.get(f"{v}|{u['name']}")
                if a and a["pos"]:
                    pay = a["pos"] * float(x["markPx"]) * float(x["funding"])
                    a["cash"] -= pay
                    a["funding"] -= pay


async def _ticker(ws, c: httpx.AsyncClient):
    n = 0
    while True:
        await asyncio.sleep(5)
        n += 1
        _meta["up"] = _meta.get("up", 0) + 5
        _housekeeping()
        if n % 6 == 0:
            await ws.send(json.dumps({"method": "ping"}))
            _save()
        if n % 24 == 0 and (not _books or _now() - max(b["at"] for b in _books.values()) > FEED_STALE_S):
            raise ConnectionError("no order book updates")
        hour = _iso()[:13]
        if _meta.get("funding_hour") != hour:
            if _meta.get("funding_hour"):
                try:
                    await _funding(c)
                except Exception as e:
                    logger.warning(f"mm_paper: funding skipped: {e}")
            _meta["funding_hour"] = hour


async def run_forever():
    import websockets
    try:
        _load()
    except Exception as e:
        logger.error(f"mm_paper: not started, state unreadable: {e}")
        raise
    async with httpx.AsyncClient(timeout=20) as c:
        while True:
            tick = None
            try:
                await _load_fees(c)
                async with websockets.connect(WS, ping_interval=None, max_size=2 ** 22) as ws:
                    for coin in MARKETS + [CONTROL]:
                        for typ in ("l2Book", "bbo", "trades"):
                            await ws.send(json.dumps({"method": "subscribe", "subscription": {"type": typ, "coin": coin}}))
                    logger.info(f"mm_paper: quoting {len(MARKETS)} markets on paper")
                    tick = asyncio.create_task(_ticker(ws, c))
                    while True:
                        recv = asyncio.create_task(ws.recv())
                        await asyncio.wait({recv, tick}, return_when=asyncio.FIRST_COMPLETED)
                        if tick.done():
                            recv.cancel()
                            tick.result()
                        m = json.loads(await recv)
                        if m.get("channel") == "l2Book":
                            on_book(m["data"])
                        elif m.get("channel") == "bbo":
                            on_bbo(m["data"])
                        elif m.get("channel") == "trades":
                            for t in m["data"]:      # the replay after subscribing is older than any quote: no fills
                                on_trade(t)
            except asyncio.CancelledError:
                _save()
                raise
            except Exception as e:
                logger.warning(f"mm_paper: reconnect after {type(e).__name__}: {e}")
            finally:
                if tick:
                    tick.cancel()
                _pull()
                _books.clear()
            await asyncio.sleep(10)


def get_status() -> Dict:
    rows = [json.loads(l) for l in J.read_text().splitlines() if l.strip()] if J.exists() else []
    try:
        st = json.loads(STATE.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        st = {}
    days = [r for r in rows if r["event"] == "DAY" and not r["partial"]]
    out: Dict = {"started": (st.get("meta") or {}).get("started"), "saved": st.get("saved"), "full_days": len(days)}
    for v in VARIANTS:
        ks = [f"{v}|{c}" for c in MARKETS]
        per_day = [sum(d["pnl"].get(k, 0) for k in ks) for d in days]
        mk = defaultdict(list)
        for r in rows:
            if r["event"] == "MARK" and r["h"] == 300 and r["k"] in ks:
                mk[r["k"]].append((r["bps"], r["usd"]))
        flat = [x for y in mk.values() for x in y]
        fills = [r for r in rows if r["event"] == "FILL" and r["k"] in ks]
        per_market = {c: round(sum(d["pnl"].get(f"{v}|{c}", 0) for d in days), 2) for c in MARKETS}
        sd = S.stdev(per_day) if len(per_day) > 1 else 0
        out[v] = {"fills": len(fills), "volume_usd": round(sum(r["usd"] for r in fills)),
                  "net_usd": round(sum(per_day), 2),
                  "usd_per_day": round(S.mean(per_day), 2) if per_day else None,
                  "t_days": round(S.mean(per_day) / (sd / math.sqrt(len(per_day))), 2) if sd else None,
                  "net_without_best_market": round(sum(per_market.values()) - max(per_market.values()), 2),
                  "markout_5m_bps": round(sum(b * u for b, u in flat) / sum(u for _, u in flat), 1) if flat else None,
                  "per_market": per_market,
                  "control_nvda_usd": round(sum(d["pnl"].get(f"{v}|{CONTROL}", 0) for d in days), 2),
                  "forced_exits": {k.split("|")[1]: a["forced"] for k, a in (st.get("acct") or {}).items() if k in ks and a["forced"]}}
    return out


def weekly_line() -> str:
    s = get_status()
    n = s["full_days"]
    if not n:
        return "• Marktmaker (papier, 10 kleine HL-markten): nog geen volle dag"
    f, b = s["front"], s["back"]
    if _now() - datetime.fromisoformat(s["saved"]).timestamp() > 900:
        return f"• Marktmaker (papier): ligt stil sinds {s['saved'][:16]} UTC"
    t = (f"• Marktmaker (papier, 10 kleine HL-markten, max $200 per markt): dag {n}/{TEST_DAYS}, vooraan {f['net_usd']:+.2f}$, "
         f"achteraan {b['net_usd']:+.2f}$")
    if n >= TEST_DAYS:
        ok = f["net_usd"] > 0 and (f["t_days"] or 0) >= 2 and f["net_without_best_market"] > 0 and b["net_usd"] >= 0
        t += " → haalt de lat, beslissing aan Joris" if ok else " → haalt de lat niet, stoppen"
    return t


if __name__ == "__main__":
    print(json.dumps(get_status(), indent=1))
