#!/home/app/bqenv/bin/python
"""One-off (Joris 3/12): how many old P2PK coins (2009-2012 rewards, public key on chain) were spent per
month since 2021, vs the last 30 days. ~40 GiB scan: run after the 08:00 UTC quota reset.
Writes data/p2pk_history.json and sends a Telegram summary."""
import json, os, subprocess
from pathlib import Path
os.environ.setdefault("GOOGLE_APPLICATION_CREDENTIALS", "/opt/polymarket-insider/secrets/gcp.json")
import sys
sys.path.insert(0, "/opt/polymarket-insider/scripts")
import bq_guard

OUT = Path("/home/app/sentinel/p2pk_history.json")
Q = """SELECT FORMAT_DATE('%Y-%m', DATE(t.block_timestamp)) m, COUNT(*) n, SUM(i.value)/1e8 btc,
  COUNTIF(i.value >= 49e8) n50
FROM `bigquery-public-data.crypto_bitcoin.transactions` t, UNNEST(t.inputs) i
WHERE t.block_timestamp_month >= '2021-01-01' AND i.type = 'pubkey'
GROUP BY m ORDER BY m"""
Q30 = """SELECT COUNT(*) n, SUM(i.value)/1e8 btc, COUNTIF(i.value >= 49e8) n50
FROM `bigquery-public-data.crypto_bitcoin.transactions` t, UNNEST(t.inputs) i
WHERE t.block_timestamp_month >= DATE_TRUNC(DATE_SUB(CURRENT_DATE(), INTERVAL 31 DAY), MONTH)
  AND t.block_timestamp >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 30 DAY) AND i.type = 'pubkey'"""


def main():
    rows = [dict(m=r.m, n=r.n, btc=float(r.btc or 0), n50=r.n50) for r in bq_guard.run(Q, 'p2pk_history')]
    r30 = dict(next(iter(bq_guard.run(Q30, 'p2pk_history30'))).items())
    r30 = {k: float(v or 0) for k, v in r30.items()}
    OUT.write_text(json.dumps({"months": rows, "last30": r30}, indent=1))
    full = [r for r in rows if r["m"] < rows[-1]["m"]]
    by_year = {}
    for r in full:
        y = r["m"][:4]
        by_year.setdefault(y, []).append(r["btc"])
    lines = [f"{y}: gem. {sum(v) / len(v):,.0f} BTC/maand" for y, v in by_year.items()]
    top = sorted(full, key=lambda r: -r["btc"])[:3]
    msg = ("📊 <b>Oude bitcoin (2009-2012, publieke sleutel zichtbaar) die bewoog</b>\n"
           f"Laatste 30 dagen: <b>{r30['btc']:,.0f} BTC</b> ({r30['n']:,.0f} munten, waarvan {r30['n50']:,.0f} hele 50-BTC-beloningen)\n"
           + "\n".join(lines) + "\nDrukste maanden: " + ", ".join(f"{r['m']} {r['btc']:,.0f}" for r in top)
           + "\nDetails volgen in de chat met Claude.")
    subprocess.run(["python3", "/opt/polymarket-insider/scripts/send_telegram.py", msg], timeout=30)
    print(msg)


if __name__ == "__main__":
    main()
