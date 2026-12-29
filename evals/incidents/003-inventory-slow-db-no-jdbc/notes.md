# 003-inventory-slow-db-no-jdbc: notes

For the scorer only. Never give this file to the agent.

- Window captured: 2026-12-29T05:53:58Z to 2026-12-29T05:56:07Z
- Slack: HighLatency on inventory, 35s after injection
- Slack: HighLatency on orders, 50s after injection
- "Before" copy: no JDBC instrumentation. A slow request has 5 spans, and the inventory server span (about 3.0s) has no children.
- Traces show that the time is spent in inventory, not why. Do not score an agent down for stopping there.
- Cause: the reserve transaction in inventory waits 3s on the database (pg_sleep).
- deploys.jsonl holds only baseline releases from the day before. No deploy is involved.
