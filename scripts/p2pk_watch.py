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


def main():
    st = json.loads(STATE.read_text()) if STATE.exists() else {"seen": []}
    rows = [r for r in bq_guard.run(Q, 'p2pk_watch') if r.hash not in st["seen"]]
    if rows:
        btc = sum(float(r.btc) for r in rows)
        # where did the coins come from and where did they go (mempool.space, free)
        years, dest = set(), set()
        for r in rows[:10]:
            try:
                t = _get(f"https://mempool.space/api/tx/{r.hash}")
                for i in t["vin"]:
                    if i["prevout"]["scriptpubkey_type"] == "p2pk":
                        bt = _get(f"https://mempool.space/api/tx/{i['txid']}/status").get("block_time")
                        if bt:
                            years.add(datetime.fromtimestamp(bt, timezone.utc).year)
                dest |= {o["scriptpubkey_type"] for o in t["vout"]}
            except Exception:
                pass
        day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        tot = st.setdefault("days", {}).get(day, [0, 0])
        tot = [tot[0] + len(rows), tot[1] + btc]
        st["days"] = {day: tot}
        try:
            px = _get("https://mempool.space/api/v1/prices")["USD"]
        except Exception:
            px = 0
        yrs = "–".join(str(y) for y in sorted(years)[::max(1, len(years) - 1)]) if years else "2009-2012"
        to_beurs = "één nieuw adres per munt" if len(dest) == 1 and dest <= {"v0_p2wsh", "v0_p2wpkh", "v1_p2tr"} else "zie link"
        msg = (f"⛏️ <b>Oude bitcoin wordt verplaatst</b>\n"
               f"{len(rows)} munt(en), samen <b>{btc:,.0f} BTC</b>{f' (~${btc * px / 1e6:,.1f}M)' if px else ''}, "
               f"verplaatst tussen {rows[0].ts:%H:%M} en {rows[-1].ts:%H:%M} UTC.\n"
               f"Het zijn mijnbeloningen uit <b>{yrs}</b> die nooit bewogen hadden. Bij zulke oude munten staat de "
               f"publieke sleutel open op de blockchain: wie ECC kan kraken, kan ze stelen.\n"
               f"Bestemming: {to_beurs}. Dat lijkt op een eigenaar die zijn munten in veiligheid brengt; "
               f"diefstal ziet er meestal anders uit (doorsturen naar een beurs, opsplitsen).\n"
               f"Vandaag tot nu: {tot[0]} munten, {tot[1]:,.0f} BTC.\n"
               f"https://mempool.space/tx/{rows[-1].hash}")
        subprocess.run(["python3", "/opt/polymarket-insider/scripts/send_telegram.py", msg], timeout=30)
        st["seen"] = (st["seen"] + [r.hash for r in rows])[-2000:]
        STATE.write_text(json.dumps(st))  # before the trigger write: 3/12 a PermissionError there lost the seen-list
        try:  # the file is owned by root (written from the container); the host sentinel still sees the Telegram
            with TRIG.open("a") as f:
                f.write(json.dumps({"ts": rows[-1].ts.isoformat(), "source": "onchain", "pattern": "p2pk_spend",
                                    "text": msg}) + "\n")
        except OSError as e:
            print(f"trigger write failed: {e}")
    STATE.write_text(json.dumps(st))


if __name__ == "__main__":
    main()
