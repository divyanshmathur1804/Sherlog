#!/usr/bin/env bash
# Fill evals/incidents/<name>/ with the evidence from one time window.
#
#   evals/capture.sh <name> <start> <end>
#   evals/capture.sh 002-payments-lag 2026-12-28T06:00:00Z 2026-12-28T06:05:00Z
#
# Times are UTC. Needs Zipkin running: it keeps traces in memory, so capture before restarting it.
# The folder is for the agent, so lines the fault-injection code logs about itself, and traces of
# the fault admin calls, are left out: they name the answer.
# ZIPKIN_URL and DEPLOYS_FILE override the defaults. truth.json and notes.md are left alone.
set -euo pipefail

[[ $# -eq 3 ]] || { sed -n '2,10p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//' >&2; exit 2; }

python3 - "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)" "$@" <<'PY'
import gzip
import json
import os
import re
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

root, name, start_arg, end_arg = Path(sys.argv[1]), *sys.argv[2:]
SERVICES = ("orders", "payments", "inventory")
TRACE_LIMIT = 10000  # Zipkin returns only 10 traces unless told otherwise


def when(text):
    t = datetime.fromisoformat(text)
    if t.tzinfo is None:
        sys.exit(f"time needs a timezone, such as a trailing Z: {text}")
    return t


if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name):
    sys.exit(f"bad incident name: {name}")
start, end = when(start_arg), when(end_arg)
if start >= end:
    sys.exit("start must be before end")


def rows(path, key):
    """(time, row) for each JSON line that has a readable timestamp."""
    if not path.exists():
        return
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", errors="replace") as f:
        for line in f:
            try:
                row = json.loads(line)
                yield when(row[key]), row
            except (ValueError, KeyError, TypeError):
                continue


def gives_away(row):
    """True for what the fault-injection code says about itself."""
    logger = row.get("log", {}).get("logger", "")
    return ".fault." in logger or "fault" in row or "INJECTED FAULT" in row.get("message", "")


out = root / "evals/incidents" / name
(out / "logs").mkdir(parents=True, exist_ok=True)

# Logs. Services write to <service>/logs, or to logs/ when started from the repo root.
for service in SERVICES:
    files = [f for d in (root / service / "logs", root / "logs") for f in d.glob(f"{service}.log*")]
    found = sorted((r for f in files for r in rows(f, "@timestamp") if start <= r[0] <= end), key=lambda r: r[0])
    kept = [r for _, r in found if not gives_away(r)]
    (out / "logs" / f"{service}.log").write_text("".join(json.dumps(r) + "\n" for r in kept))
    note = f" ({len(found) - len(kept)} fault-injection lines left out)" if len(found) > len(kept) else ""
    print(f"logs/{service}.log: {len(kept)} lines{note}" + ("" if found else "  <-- nothing in the window"))

# Traces. endTs and lookback are both in milliseconds.
end_ms = int(end.timestamp() * 1000)
lookback_ms = end_ms - int(start.timestamp() * 1000)
url = (f"{os.environ.get('ZIPKIN_URL', 'http://localhost:9411')}/api/v2/traces"
       f"?endTs={end_ms}&lookback={lookback_ms}&limit={TRACE_LIMIT}")
with urllib.request.urlopen(url, timeout=60) as response:
    traces = json.load(response)
truncated = len(traces) >= TRACE_LIMIT
traces = [t for t in traces if "/api/admin/faults" not in json.dumps(t)]
(out / "traces.json").write_text(json.dumps(traces) + "\n")
print(f"traces.json: {len(traces)} traces" + ("  <-- hit the limit, some are missing" if truncated else ""))

# Deploys: everything up to the end, so earlier baseline releases are included.
deploys_file = Path(os.environ.get("DEPLOYS_FILE") or root / "sandbox/deploys.jsonl")
deploys = [row for t, row in rows(deploys_file, "ts") if t <= end]
(out / "deploys.jsonl").write_text("".join(json.dumps(d) + "\n" for d in deploys))
print(f"deploys.jsonl: {len(deploys)} events")

# Every alert the investigator handled, in arrival order, with its answers. One fault can raise
# several, and which arrives first varies from run to run.
runs = [run for t, run in rows(root / "investigator/runs.jsonl", "time") if start <= t <= end]
alerts = list({(r["alert"].get("alert_id"), r["alert"].get("started_at")): r["alert"] for r in runs}.values())
(out / "alert.json").write_text(json.dumps(alerts, indent=2) + "\n")
(out / "summary.md").write_text("".join(
    f"## {r['alert'].get('alertname')} on {r['alert'].get('service')} ({r['model']})\n\n{r['response']}\n\n"
    for r in runs if r.get("response")))
names = ", ".join(f"{a.get('alertname')} on {a.get('service')}" for a in alerts)
print(f"alert.json: {len(alerts)} alert(s){': ' + names if alerts else '  <-- none in the window'}")
PY
