# 003-inventory-slow-db: notes

For the scorer only. Never give this file to the agent.

- Window captured: 2026-12-29T06:01:00Z to 2026-12-29T06:03:03Z
- Slack: HighLatency on inventory, 31s after injection
- Slack: HighLatency on orders, 46s after injection
- JDBC instrumentation on (datasource-micrometer 2.3.1, all three services). A slow request has 16 spans.
- One inventory query span takes about 3006ms of the 3015ms inventory request.
- LEAK: that span's SQL is "select pg_sleep(?)", which shows the slowness is artificial. Fix before scoring an agent on this case.
- deploys.jsonl holds only baseline releases from the day before. No deploy is involved.
