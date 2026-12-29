# Eval fixtures

One folder per incident under `incidents/`.

| File | Contents | Agent may see it |
|---|---|---|
| `alert.json` | A list of the incident's alert messages, in arrival order | yes |
| `logs/` | The services' JSON log files for the incident | yes |
| `traces.json` | Traces exported from Zipkin | yes |
| `deploys.jsonl` | Deploy and rollback events, from `sandbox/deploys.jsonl` | yes |
| `summary.md` | The alert-only investigator's answers, the baseline to beat | **no** |
| `truth.json` | What was broken, and when | **no** |
| `notes.md` | Notes for you and the scorer | **no** |

Fill a folder with `evals/capture.sh <name> <start> <end>`.

Give the agent the listed files, not the folder: its name and `truth.json` both give away answers.
