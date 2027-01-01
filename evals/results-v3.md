# v3 results

Nine agent runs, three per incident, at commit `55e5b59`, on 2026-12-30. Expected answers are the
`## Expected` blocks in each incident's `notes.md`, written before these runs. The definition of
category was added to the report after v2 runs had been seen, so a correct category on 001 shows the
agent followed the definition.

The nine runs are saved in `evals/agent_runs-v3.jsonl`.

## Scores

| Incident | Strict (headline) | Core | What fails the strict score |
|---|---|---|---|
| 001 | 3/3 | 3/3 | nothing |
| 002 | 0/3 | 3/3 | no start time in any run; one also omits that processing used to take milliseconds |
| 003 | 0/3 | 3/3 | no start time and no effect on orders' requests in any run; one also omits that the reason is not recorded |
| **Total** | **3/9** | **9/9** | |

- **Strict:** every part of the Expected sentence, including effect on callers and start time.
- **Core:** what is failing and in which service. Added after the runs.

Chosen after the runs:
- A part may appear anywhere in the report, in `root_cause` or a claim. Counting only `root_cause`
  would give a strict score of **0/9**.
- A start time passes if it is within one minute. No result depended on this.

## Rescored with the v4a rules

So that v3 and v4a are compared with one scorer. The rules are under Scoring in `evals/README.md`.

| Incident | Strict | Core |
|---|---|---|
| 001 | 3/3 | 3/3 |
| 002 | 0/3 | 3/3 |
| 003 | 0/3 | 3/3 |
| **Total** | **3/9** | **9/9** |

The totals do not change. v3 reports have no `started_at` or `affected` field, so both were read from
anywhere in the report, which favours v3. All three 001 reports give 06:07:06 and name orders. No 002
or 003 report gives a start time, so those fail whatever else they say.

## Why start times are missing

| Incident | Cause |
|---|---|
| 002, 003 | The agent was never asked for a start time once the prompt changed to `submit_report`. |
| 002 | The data was readable in `search_logs` (`durationMs` by time bucket), so it could have reported it anyway. |
| 003 | The tools also made it hard: durations and timestamps were never in the same place. |

## Do the cited results support the claims?

The first v3 run of each incident, chosen by position. 7 claims are supported, 4 partly, 0 not.

| Run | Claim (shortened) | Cited | What the results show | Supports |
|---|---|---|---|---|
| 001 | Orders logged 142 failed inventory calls (500, then 502), from 06:07:06 through 06:07:59 | E1 | Those values. 06:07:59 is where the search window stops (06:08:00); the recording has 190 failures up to 06:08:17 | partly |
| 001 | Inventory logged 142 errors over the same interval; a trace shows inventory returning 500 before orders returns 502 | E5, E6 | 142 errors in the same cut-off window. The trace shows both statuses and which call contains which, with no times or order | partly |
| 001 | The available logs expose no more specific cause | E5, E10 | Inventory ERROR lines up to 06:08:00, and one request's lines. The run also searched WARN and above (E8, not cited), but not INFO lines as a whole | partly |
| 002 | Processing went from about 1–4 ms to 10s; events fell from 24–27 per 10s to about one | E1 | The same, with earlier durations of 0–6 ms | yes |
| 002 | Orders kept producing 26–27 per 10s, so no drop in orders explains it | E2 | Steady counts across the recording | yes |
| 002 | One trace: 10,006 ms processing, 48,172 ms queue wait, no errors | E13 | Exactly that | yes |
| 002 | No payments WARN or ERROR lines; no payments deploy in the previous six hours | E7, E12, E4 | No matches over the whole recording (two minutes); no deploys in six hours | yes |
| 003 | Five requests in the alert window took 3.055–3.088s | E3 | Those five, which are the slowest of 123 | yes |
| 003 | Three slow traces show `check_stock_ledger` at 3007–3010 ms, other work much shorter | E4, E8, E9 | The same; next longest listed span is 25 ms | yes |
| 003 | No inventory deploy in the previous 24 hours | E2 | None in the 24 hours to 10:13:30 | yes |
| 003 | No request errors; orders warned that it held a database connection across the call | E4, E8, E9 | No errors in those three. The warning is written by `get_trace`, not logged by orders | partly |

All 9 reports were accepted and named the right service and failure (strict score 3/9); in the 3 runs
checked, 4 of 11 claims went further than their evidence.

## Is root_cause supported?

`root_cause` cites no IDs and nothing checks it, so each one is judged against every result in its
run. Same three runs: 2 supported, 1 partly, 0 not.

| Run | What it states | What the run's results show | Supports |
|---|---|---|---|
| 001 | The alert comes from inventory failures: its reserve endpoint returns 500, orders returns 502. The evidence does not show why | Orders' errors name inventory and its 500; inventory's errors start 16ms earlier; a trace shows both statuses | yes |
| 002 | Payments falls behind because processing slowed to about 10s, while orders kept the same rate. The evidence does not show why | Durations rise to 10s, one event per 10s against 26–27 arriving, queue waits growing to 48s | yes |
| 003 | Inventory latency is driven by `check_stock_ledger`, about 3s in multiple slow requests. No inventory deploy in 24 hours | The query takes 3s in the three slowest of 123 requests. The run never looked at how many requests were slow | partly |

The 003 verdict was the closest call, and the project owner made it: partly, by the same test as the
claims. Three matching requests do not show what slowed the others. The alert's p95 of 3.175s matches
them, but it is not a tool result.

## Next

Changes for v4 come from failures on these three incidents, so a better score on them is expected.
The untouched incident is the real test.

- **v4a:** the report changes:
  - add `started_at` and `affected`, both allowing unknown;
  - ask the report to state what was searched (window and levels).
- **v4b:** the tool-output pass:
  - add timestamps to `find_traces` and `get_trace`;
  - have `search_logs` say when matches continue past `window_end`;
  - label the held-connection warning as derived from the trace.
- **To consider, in v4a if adopted:** require `root_cause` to cite IDs.
