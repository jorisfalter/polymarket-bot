#!/usr/bin/env python3
"""Temporary Cuba watch (Joris 2026-12-27: "ok", extended the same day). Host cron, every 5 min, stops itself on
2027-02-01 05:00 UTC.

Telegram, max 3/day in total:
- a strike or invasion market (any end date; new ones are found by search) crosses 30%, again at 50%;
  the level at first sight is the baseline, so a new market that opens at 35% is silent until 50%;
- strike, invasion, Diaz-Canel in custody or regime falls: >= 15 points above its lowest price of the last 24h
  (volume >= $50k, spread <= 6c, max once per 24h per market);
- one of three fresh wallets trades >= $100 in any Cuba market. Last slot of the day is kept for price alarms.
Every alert logs Hyperliquid marks, to see afterwards whether a proxy moved. No orders.
State + journal: /home/app/sentinel/cuba_watch.json(l). --dry: print, send and store nothing."""
import json, re, subprocess, sys, time, urllib.request as U
from datetime import datetime, timezone
from pathlib import Path

DRY = "--dry" in sys.argv
BASE = Path("/home/app/sentinel")
STATE, LOG = BASE / "cuba_watch.json", BASE / "cuba_watch.jsonl"
END = datetime(2027, 2, 1, 5, tzinfo=timezone.utc)
SEARCH = "https://gamma-api.polymarket.com/public-search?q=cuba&limit_per_type=50"
ATTACK = re.compile(r"\b(strikes?|invade|invasion)\b.*\bCuba\b|\bCuba\b.*\b(strikes?|invasion)\b", re.I)
WATCH = re.compile(r"Diaz-Canel in US custody|Cuban regime falls", re.I)
JUMP, MIN_VOL, MAX_SPREAD = 0.15, 50_000, 0.06
WALLETS = {"0xeecd4c937361970f4b09eb6a23df867b1069785d": "nuttyosprey0105",
           "0xf1b72294f0090623b674ab7a39b08f2f6e660403": "wittyfox4111",
           "0xf8746455c58e45e9356a33331ded5d50df5196c0": "splashyant2154"}
CAP, LEVELS, MIN_USD = 3, (0.30, 0.50), 100


def get(url, body=None):
    h = {"User-Agent": "Mozilla/5.0", "Content-Type": "application/json"}
    return json.load(U.urlopen(U.Request(url, json.dumps(body).encode() if body else None, h), timeout=20))


def markets(now):
    """Open attack/custody/regime markets, soonest end date first."""
    out = {}
    for e in get(SEARCH).get("events", []):
        for m in e.get("markets", []):
            q, end = m.get("question") or "", m.get("endDate")
            attack = bool(ATTACK.search(q))
            if m.get("closed") or not end or not (attack or WATCH.search(q)) or not m.get("clobTokenIds"):
                continue
            if datetime.fromisoformat(end.replace("Z", "+00:00")) <= now or "Yes" not in json.loads(m["outcomes"]):
                continue
            out[m["conditionId"]] = {"q": q, "end": end, "attack": attack, "vol": float(m.get("volume") or 0), "slug": e["slug"],
                                     "tok": json.loads(m["clobTokenIds"])[json.loads(m["outcomes"]).index("Yes")]}
    return dict(sorted(out.items(), key=lambda z: z[1]["end"]))


def price_alarms(st, ms, t):
    """Messages for level crossings and 24h jumps; updates price history, commits level/jump via the returned keys."""
    msgs, commits, lv, hist, jumped = [], [], st.setdefault("levels", {}), st.setdefault("hist", {}), st.setdefault("jumped", {})
    for c, m in ms.items():
        p = m["p"]
        low = min((x[1] for x in hist.get(c, []) if t - x[0] <= 86400), default=p)
        hist[c] = [x for x in hist.get(c, []) if t - x[0] <= 86400] + [[t, p]]
        lvl = sum(p >= x for x in LEVELS)
        first = c not in lv
        lv.setdefault(c, lvl)
        why = commit = None
        if m["attack"] and not first and lvl > lv[c]:
            why, commit = "", ("levels", c, lvl)
        elif p - low >= JUMP and m["vol"] >= MIN_VOL and t - jumped.get(c, 0) > 86400:
            why, commit = f" (was {low*100:.0f}% in de laatste 24 uur)", ("jumped", c, t)
        if commit:
            msgs.append(f"<b>{p*100:.0f}%</b>{why}: <a href=\"https://polymarket.com/event/{m['slug']}\">{m['q']}</a>")
            commits.append(commit)
            commits.append(("jumped", c, t))    # a level alarm also counts as the jump alarm
    if msgs:                                    # several markets jump together: one message
        return [("🇨🇺 <b>Cuba-kansen springen omhoog</b>\n" + "\n".join(msgs) +
                 "\nLet op: dit zijn marktprijzen, geen bevestigd nieuws.", True, commits)]
    return []


def main():
    now = datetime.now(timezone.utc)
    if now >= END:
        return
    st = json.loads(STATE.read_text()) if STATE.exists() else {"level": 0, "seen": {}, "sent": {}}
    day = now.strftime("%Y-%m-%d")
    sent = st["sent"].get(day, 0)
    ms = {}
    try:
        for c, m in markets(now).items():
            try:
                b = get(f"https://clob.polymarket.com/book?token_id={m['tok']}")
                bid, ask = max(float(x["price"]) for x in b["bids"]), min(float(x["price"]) for x in b["asks"])
            except Exception:
                continue                        # empty or closed book
            if ask - bid <= MAX_SPREAD:
                ms[c] = {**m, "p": (bid + ask) / 2}
    except Exception as e:
        print(day, "markets", e)                # wallets are still checked
    msgs = price_alarms(st, ms, now.timestamp())   # (text, is_price, commit)
    near = next((m for m in ms.values() if m["attack"]), None)
    p = near and near["p"]
    for u, name in WALLETS.items():
        try:
            rows = get(f"https://data-api.polymarket.com/v2/activity?user={u}&limit=100")["data"]
        except Exception as e:
            print(day, name, e)
            continue
        t = [r for r in rows if r["type"] == "TRADE" and "cuba" in (r.get("title") or "").lower()]
        last = max((r["timestamp"] for r in t), default=0)
        if u not in st["seen"]:                 # first run: baseline only
            st["seen"][u] = last
            continue
        new, agg = [r for r in t if r["timestamp"] > st["seen"][u]], {}
        for r in new:
            k = (r["side"], r["outcome"], r["title"])
            a = agg.setdefault(k, [0, 0]); a[0] += r["usdc_size"]; a[1] += r["size"]
        lines = [f"{'koopt' if s == 'BUY' else 'verkoopt'} {'JA' if o == 'Yes' else 'NEE'} voor ${v[0]:,.0f} op {v[0]/v[1]*100:.0f}c: {q}"
                 for (s, o, q), v in agg.items() if v[0] >= MIN_USD and v[1]]
        if lines:
            msgs.append((f"🇨🇺 <b>Cuba-wallet {name}</b>\n" + "\n".join(lines) +
                         (f"\n{near['q']} {p*100:.0f}%" if near else "") + f"\n<a href=\"https://polymarket.com/profile/{u}\">wallet</a>", False, (u, last)))
        elif new:
            st["seen"][u] = last
    for text, is_price, commit in msgs:
        go = sent < (CAP if is_price else CAP - 1)
        if DRY:
            print("DRY", go, text)
            continue
        if go:
            r = subprocess.run([sys.executable, str(Path(__file__).with_name("send_telegram.py")), text], capture_output=True, text=True)
            if "sent" not in r.stdout:
                print(day, "telegram failed")   # not committed: retried next run
                continue
            sent += 1
        if is_price:
            for k, c, v in commit:
                st[k][c] = v
        else:
            st["seen"][commit[0]] = commit[1]
        try:
            mids = {**get("https://api.hyperliquid.xyz/info", {"type": "allMids", "dex": "xyz"}), **get("https://api.hyperliquid.xyz/info", {"type": "allMids"})}
        except Exception:
            mids = {}
        with LOG.open("a") as f:
            f.write(json.dumps({"ts": now.isoformat(), "p_strike": p, "sent": go, "text": text,
                                "hl": {c: mids.get(c) for c in ("xyz:CL", "xyz:BRENTOIL", "xyz:GOLD", "xyz:SP500", "xyz:XYZ100", "BTC")}}) + "\n")
    st["sent"] = {day: sent}
    st["last_ok"], st["p_strike"] = now.isoformat(), p
    if not DRY:
        STATE.write_text(json.dumps(st))


if __name__ == "__main__":
    main()
