"""Manual BTC short for Joris (approved in chat 2026-12-03). Usage inside the container:
  python - status
  python - open <margin_usd> <stop_pct|stop_price>   10x isolated short + reduce-only stop on the exchange
  python - close
Journal: data/manual_trades.jsonl"""
import json, os, sys, time
from datetime import datetime, timezone
import eth_account
from hyperliquid.exchange import Exchange
from hyperliquid.info import Info
from hyperliquid.utils import constants

LEV = 10
J = "/app/data/manual_trades.jsonl"
acct = os.environ["HL_ACCOUNT"]
info = Info(constants.MAINNET_API_URL, skip_ws=True, timeout=15)
ex = Exchange(eth_account.Account.from_key(os.environ["HL_API_KEY"]), constants.MAINNET_API_URL,
              account_address=acct, timeout=15)


def log(rec):
    rec["ts"] = datetime.now(timezone.utc).isoformat()
    open(J, "a").write(json.dumps(rec) + "\n")
    print(json.dumps(rec))


def status():
    st = info.user_state(acct)
    spot = info.spot_user_state(acct)
    usdc = sum(float(b["total"]) for b in spot["balances"] if b["coin"] == "USDC")
    print("perp accountValue", st["marginSummary"]["accountValue"], "withdrawable", st["withdrawable"], "spot USDC", usdc)
    for p in st["assetPositions"]:
        q = p["position"]
        print(q["coin"], q["szi"], "entry", q["entryPx"], "upnl", q["unrealizedPnl"], "liq", q["liquidationPx"],
              "margin", q["marginUsed"])
    for o in info.frontend_open_orders(acct):
        print("order", o["coin"], o["side"], o["sz"], o.get("triggerPx"), o.get("orderType"), o["oid"])
    print("BTC mid", info.all_mids()["BTC"])


def open_short(margin, stop_pct):
    px = float(info.all_mids()["BTC"])
    sz = round(margin * LEV / px, 5)
    assert sz * px >= 10.5, f"too small: {sz * px:.2f}"
    r = ex.update_leverage(LEV, "BTC", False)
    assert r.get("status") == "ok", r
    f = ex.market_open("BTC", False, sz, None, 0.01)
    st = f["response"]["data"]["statuses"][0]
    assert "filled" in st, f
    fill_px, fill_sz = float(st["filled"]["avgPx"]), float(st["filled"]["totalSz"])
    trig = round(stop_pct) if stop_pct > 1000 else round(fill_px * (1 + stop_pct / 100))  # >1000 = absolute price
    s = ex.order("BTC", True, fill_sz, round(trig * 1.05),
                 {"trigger": {"triggerPx": trig, "isMarket": True, "tpsl": "sl"}}, reduce_only=True)
    ok = "resting" in s["response"]["data"]["statuses"][0]
    log({"event": "OPEN", "coin": "BTC", "side": "short", "sz": fill_sz, "px": fill_px, "lev": LEV,
         "stop": trig, "stop_ok": ok, "stop_resp": str(s)[:300]})
    if not ok:
        print("STOP NOT PLACED -> closing"); close()


def close():
    r = ex.market_close("BTC", None, None, 0.03)
    log({"event": "CLOSE", "coin": "BTC", "resp": str(r)[:300]})
    for o in info.frontend_open_orders(acct):
        if o["coin"] == "BTC":
            ex.cancel("BTC", o["oid"])


cmd = sys.argv[1]
if cmd == "status": status()
elif cmd == "open": open_short(float(sys.argv[2]), float(sys.argv[3])); status()
elif cmd == "close": close(); status()
