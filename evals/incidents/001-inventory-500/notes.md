# 001-inventory-500: notes

For the scorer only. Never give this file to the agent.

- Window captured: 2026-12-29T06:06:06Z to 2026-12-29T06:08:18Z
- Slack: HighErrorRate on orders, 40s after injection
- Slack: HighErrorRate on inventory, 44s after injection
- Cause: inventory's reserve endpoint returns 500 ("Stock reservation failed") before touching the database. orders then returns 502.
- Root-cause service: inventory. The orders alert is a symptom, and it arrived first in this run.
- No deploy is involved: deploys.jsonl holds only baseline releases from the day before.
- The evidence shows where and what fails, not why. Do not require an underlying reason when scoring.
