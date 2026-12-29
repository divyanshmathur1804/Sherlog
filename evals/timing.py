"""Seconds from each fault injection to the Slack messages that followed it.

Run: python3 evals/timing.py
"""
import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read(path):
    if not path.exists():
        return []
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    for row in rows:
        row["at"] = datetime.fromisoformat(row["ts"])
    return rows


faults = read(ROOT / "sandbox/injected.jsonl")
posts = read(ROOT / "investigator/posts.jsonl")

for i, fault in enumerate(faults):
    if fault["action"] != "on":
        continue
    # A run lasts until the next injection. Alerts can post after the fault is switched off.
    end = next((f["at"] for f in faults[i + 1:] if f["action"] == "on"), None)
    print(f"{fault['ts']} {fault['service']} {fault['fault']}")
    run = [p for p in posts if p["at"] >= fault["at"] and (end is None or p["at"] < end)]
    for p in run:
        print(f"  +{(p['at'] - fault['at']).total_seconds():.0f}s {p['alertname']} {p['service']}")
    if not run:
        print("  no Slack message recorded")
