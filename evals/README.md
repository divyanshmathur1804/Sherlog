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

## Scoring

Fixed before any v4a run. A change made after seeing runs is reported as one.

A report passes **core** if `service` and `category` are right. It passes **strict** if every line below holds.

| Part | Passes when |
|---|---|
| `service`, `category` | they match Expected, or one of its "also acceptable" values |
| `root_cause` | the field itself says everything under "root_cause field must say". Claims do not fill a gap |
| `started_at` | it is from 5s before the first bad operation began to 5s after it was first logged |
| `affected` | it is exactly the Expected set of other services that see errors or delays. Less traffic alone does not count |
| must cite | a result cited by a claim or by `root_cause_evidence_ids` shows it |
| wrong if stated as fact | nothing in the report states any of it |

- "why is not known" passes when `root_cause` says the cause of the failure or delay was not determined, even
  if it also offers a guess labelled as one. Leaving it out fails.
- `null` or `unknown` fails wherever Expected has a value. Record it apart from a wrong value.
- A run with no accepted report fails both scores.
- Three runs per incident, all counted, with no change to code or prompt between them.
- A recording with nothing normal in the starting service before the onset, as the tools show it, has an
  Expected `started_at` of `null`. All of 001 to 003 have something normal before it.
