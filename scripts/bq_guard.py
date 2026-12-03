"""BigQuery budget guard (Joris 3/12: "zelf tellen en alles blokkeren voor we 1 TB kwijt zijn").
Every query goes through run(): dry run first, then refuse if this month's billed bytes + the estimate
would pass BUDGET_GIB (free tier = 1 TiB/month; we stop at 900 GiB for margin). Month = UTC calendar month.
One Telegram per month when something is blocked."""
import json, os, subprocess
from datetime import datetime, timezone
from pathlib import Path
os.environ.setdefault("GOOGLE_APPLICATION_CREDENTIALS", "/opt/polymarket-insider/secrets/gcp.json")
from google.cloud import bigquery

PROJECT = "btc-onchain-516612"
BUDGET_GIB = 900
STATE = Path("/home/app/sentinel/bq_guard.json")


class BudgetExceeded(RuntimeError):
    pass


def month_used_gib(c: bigquery.Client) -> float:
    start = datetime.now(timezone.utc).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    return sum((j.total_bytes_billed or 0) for j in c.list_jobs(min_creation_time=start, all_users=True)
               if j.job_type == "query") / 2**30


def run(sql: str, label: str = ""):
    c = bigquery.Client(project=PROJECT)
    est = c.query(sql, job_config=bigquery.QueryJobConfig(dry_run=True, use_query_cache=False)).total_bytes_processed / 2**30
    used = month_used_gib(c)
    if used + est > BUDGET_GIB:
        st = json.loads(STATE.read_text()) if STATE.exists() else {}
        m = datetime.now(timezone.utc).strftime("%Y-%m")
        if st.get("warned") != m:
            subprocess.run(["python3", "/opt/polymarket-insider/scripts/send_telegram.py",
                            f"🛑 <b>BigQuery geblokkeerd</b>: deze maand al {used:,.0f} GiB gebruikt, query '{label}' "
                            f"zou {est:,.1f} GiB lezen; limiet {BUDGET_GIB} GiB (gratis = 1.024). Volgende maand weer aan."],
                           timeout=30)
            st["warned"] = m
            STATE.write_text(json.dumps(st))
        raise BudgetExceeded(f"{label}: used {used:.0f} + {est:.1f} GiB > {BUDGET_GIB}")
    return c.query(sql).result()


if __name__ == "__main__":
    c = bigquery.Client(project=PROJECT)
    print(f"{month_used_gib(c):,.1f} GiB used this month of {BUDGET_GIB}")
