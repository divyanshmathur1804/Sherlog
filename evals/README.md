# Eval fixtures

One folder per incident under `incidents/`.

| File | Contents | Agent may see it |
|---|---|---|
| `alert.json` | A list of the incident's alert messages, in arrival order | yes |
| `logs/` | The services' JSON log files for the incident | yes |
| `traces.json` | Traces exported from Zipkin | yes |
| `deploys.jsonl` | Deploy and rollback events, from `sandbox/deploys.jsonl` | yes |
| `summary.md` | The alert-only investigator's answers with the current prompt, the baseline to beat. Rerun with `evals/baseline.py` | **no** |
| `summary-v1.md` | Its earlier answers, before the prompt said an alert's service may only be showing a symptom | **no** |
| `truth.json` | What was broken, and when | **no** |
| `notes.md` | Notes for you and the scorer | **no** |

Fill a folder with `evals/capture.sh <name> <start> <end>`.

Give the agent the listed files, not the folder: its name and `truth.json` both give away answers.

## Expected answers

Each scored incident's `notes.md` has an `## Expected` block, written from the recorded data only. A cause
counts against a report only if it is stated as fact: a suggestion such as "check for locks" is fine.

Category is the kind of failure as seen in the service where the problem starts, not as its callers see it.
