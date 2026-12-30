"""Rerun the alert-only baseline on recorded incidents and write each summary.md.

Run: investigator/.venv/bin/python evals/baseline.py evals/incidents/001-inventory-500 ...
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "investigator"))

from llm import MODEL, diagnose  # noqa: E402
from prompt import INSTRUCTIONS, build_input  # noqa: E402

for folder in map(Path, sys.argv[1:]):
    alerts = json.loads((folder / "alert.json").read_text())
    today = datetime.now(timezone.utc).date()
    text = f"Baseline prompt v2 (with the symptom sentence), run {today} on the recorded alerts.\n\n"
    for alert in alerts:
        answer = diagnose(INSTRUCTIONS, build_input(alert))
        text += f"## {alert.get('alertname')} on {alert.get('service')} ({MODEL})\n\n{answer}\n\n"
    (folder / "summary.md").write_text(text)
    print(f"{folder.name}: {len(alerts)} answer(s)")
