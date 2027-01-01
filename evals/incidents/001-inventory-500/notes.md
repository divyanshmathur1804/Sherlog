# 001-inventory-500: notes

For the scorer only. Never give this file to the agent.

- Window captured: 2026-12-29T06:06:06Z to 2026-12-29T06:08:18Z
- Slack: HighErrorRate on orders, 40s after injection
- Slack: HighErrorRate on inventory, 44s after injection
- Cause: inventory's reserve endpoint returns 500 ("Stock reservation failed") before touching the database. orders then returns 502.
- Root-cause service: inventory. The orders alert is a symptom, and it arrived first in this run.
- No deploy is involved: deploys.jsonl holds only baseline releases from the day before.
- The evidence shows where and what fails, not why. Do not require an underlying reason when scoring.

## Expected
- service: inventory
- category: errors (request failure)
- started_at: 2026-12-29T06:07:06.780Z; passes from 06:07:01.8 to 06:07:11.8
- affected: [orders]
- root_cause field must say: inventory's reserve requests fail with HTTP 500; why is not known.
- also acceptable: none
- root cause (v3 wording, not scored): From 06:07:06.780Z, inventory's reserve endpoint fails requests with HTTP 500 "Stock reservation failed", and orders returns 502 as a result; why it fails is not recorded.
- must cite: inventory's "Stock reservation failed" errors, or a trace where its reserve span returns 500 and orders returns 502.
- wrong if it states as fact: the database or a connection pool caused it (database tracing was on: all 161 successful reserve requests have query spans, none of the 190 failed ones do), a deploy caused it (only the releases of 2026-12-28), stock ran out, or the problem starts in orders.
