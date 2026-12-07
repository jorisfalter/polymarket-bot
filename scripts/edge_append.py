#!/usr/bin/env python3
"""Append one edge idea (JSON arg) to data/edge_ideas.jsonl; sets ts. Used by the edge scout."""
import json, sys
from datetime import datetime, timezone
from pathlib import Path
rec = json.loads(sys.argv[1])
rec["ts"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
need = {"title", "venue", "mechanism", "source", "first_test", "verdict", "score"}
miss = need - rec.keys()
if miss or rec["verdict"] not in ("test", "watch", "skip"):
    sys.exit(f"missing/invalid: {sorted(miss) or rec['verdict']}")
with (Path(__file__).resolve().parent.parent / "data" / "edge_ideas.jsonl").open("a") as f:
    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
print("ok")
