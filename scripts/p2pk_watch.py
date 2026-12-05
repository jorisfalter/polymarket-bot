#!/home/app/bqenv/bin/python
"""Hourly (host cron): Bitcoin coins with an on-chain public key (P2PK, 2009-2012 mining rewards incl.
Satoshi-era) being spent. Joris 3/12: on the morning of the post-quantum scare 16 untouched 50-BTC rewards
from blocks 29,989-33,935 (Dec 2009-Jan 2010) moved between 04:27 and 09:03 UTC. Any new spend -> Telegram.
BigQuery public dataset (project btc-onchain-516612, key secrets/gcp.json); ~0.3 GB scan per run (quota 102 GiB/day on the project)."""
import json, os, subprocess, urllib.request
from datetime import datetime, timezone
from pathlib import Path
os.environ.setdefault("GOOGLE_APPLICATION_CREDENTIALS", "/opt/polymarket-insider/secrets/gcp.json")
import sys
sys.path.insert(0, "/opt/polymarket-insider/scripts")
import bq_guard

STATE = Path("/home/app/sentinel/p2pk_state.json")
TRIG = Path("/opt/polymarket-insider/data/sentinel_triggers.jsonl")
Q = """SELECT t.block_timestamp ts, t.hash, i.value / 1e8 btc
 FROM `bigquery-public-data.crypto_bitcoin.transactions` t, UNNEST(t.inputs) i
 WHERE t.block_timestamp_month = DATE_TRUNC(CURRENT_DATE(), MONTH)
   AND t.block_timestamp >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 3 HOUR)
   AND i.type = 'pubkey' AND i.value >= 1e8
 ORDER BY ts"""  # no join to the 2009-12 partitions: that cost 3 GB/run; P2PK coins are almost all 2009-2012


def _get(url):
    return json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=15).read())


SUMMARY_EVERY_H = 24  # Joris 4/12: 6 h; 5/12 "te veel kaf" -> daily; immediate Telegram only when coins move ON


def _tg(msg: str):
    subprocess.run(["python3", "/opt/polymarket-insider/scripts/send_telegram.py", msg], timeout=30)


def _track(st: dict, rows) -> None:
    """Record each new spend: BTC, origin year, destination addresses (>= 1 BTC) to watch for onward moves."""
    pend = st.setdefault("pending", {"n": 0, "btc": 0.0, "years": [], "first": None, "last": None})
    watch = st.setdefault("watch", {})
    for r in rows:
        pend["n"] += 1
        pend["btc"] += float(r.btc)
        pend["first"] = pend["first"] or r.ts.isoformat()
        pend["last"] = r.ts.isoformat()
        try:
            t = _get(f"https://mempool.space/api/tx/{r.hash}")
            for i in t["vin"]:
                if i["prevout"]["scriptpubkey_type"] == "p2pk":
                    bt = _get(f"https://mempool.space/api/tx/{i['txid']}/status").get("block_time")
                    if bt:
                        y = datetime.fromtimestamp(bt, timezone.utc).year
                        if y not in pend["years"]:
                            pend["years"].append(y)
            for o in t["vout"]:
                if o.get("scriptpubkey_address") and o["value"] >= 1e8:
                    watch[o["scriptpubkey_address"]] = {"btc": o["value"] / 1e8, "from": r.hash}
        except Exception as e:
            print(f"mempool lookup failed {r.hash[:12]}: {e}")


def _onward(st: dict) -> None:
    """Destination addresses that spend again = the coins move on (possible sale). Telegram at once."""
    watch = st.get("watch", {})
    moved = []
    for a, w in list(watch.items()):
        try:
            d = _get(f"https://mempool.space/api/address/{a}")
        except Exception:
            continue
        if d["chain_stats"]["spent_txo_count"] + d["mempool_stats"]["spent_txo_count"] > 0:
            moved.append((a, w))
            st.setdefault("moved_on", {})[a] = w
            del watch[a]
    if moved:
        btc = sum(w["btc"] for _, w in moved)
        _tg(f"🚨 <b>Verhuisde oude bitcoin gaat verder</b>: {len(moved)} adres(sen), <b>{btc:,.0f} BTC</b> "
            f"wordt nu doorgestuurd vanaf het nieuwe adres. Dit kan een verkoop zijn (check of het naar een beurs gaat).\n"
            + "\n".join(f"https://mempool.space/address/{a}" for a, _ in moved[:5]))


def _summary(st: dict) -> None:
    now = datetime.now(timezone.utc)
    last = st.get("summary_at")
    if last and (now - datetime.fromisoformat(last)).total_seconds() < SUMMARY_EVERY_H * 3600 - 300:
        return
    st["summary_at"] = now.isoformat()
    pend = st.get("pending") or {}
    if not pend.get("n"):
        return
    try:
        px = _get("https://mempool.space/api/v1/prices")["USD"]
    except Exception:
        px = 0
    yrs = ", ".join(str(y) for y in sorted(pend["years"])) or "2009-2012"
    tot = len(st["seen"])
    _tg(f"⛏️ <b>Oude bitcoin, laatste {SUMMARY_EVERY_H} uur</b>: {pend['n']} munten, <b>{pend['btc']:,.0f} BTC</b>"
        f"{f' (~${pend["btc"] * px / 1e6:,.0f}M)' if px else ''} verhuisd "
        f"({pend['first'][11:16]}–{pend['last'][11:16]} UTC), mijnbeloningen uit {yrs}.\n"
        f"Alle naar nieuwe eigen adressen; tot nu toe is daar <b>{len(st.get('moved_on', {}))}</b> van doorgestuurd. "
        f"Verhuizen is geen verkopen. Totaal sinds 3/12: {tot} munten.")
    st["pending"] = {"n": 0, "btc": 0.0, "years": [], "first": None, "last": None}


def main():
    st = json.loads(STATE.read_text()) if STATE.exists() else {"seen": []}
    try:
        rows = [r for r in bq_guard.run(Q, 'p2pk_watch') if r.hash not in st["seen"]]
    except Exception as e:  # quota/budget: still check onward moves (free, mempool.space)
        print(f"bigquery skipped: {e}")
        rows = []
    if rows:
        _track(st, rows)
        st["seen"] = (st["seen"] + [r.hash for r in rows])[-2000:]
        STATE.write_text(json.dumps(st))
    _onward(st)
    _summary(st)
    STATE.write_text(json.dumps(st))


if __name__ == "__main__":
    main()
