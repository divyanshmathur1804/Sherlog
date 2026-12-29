# 003-inventory-slow-db: notes

For the scorer only. Never give this file to the agent.

- Window captured: 2026-12-29T10:11:28Z to 2026-12-29T10:13:31Z
- Slack: HighLatency on inventory, 45s after injection
- Slack: HighLatency on orders, 60s after injection
- JDBC instrumentation on (datasource-micrometer 2.3.1, all three services). A slow request has 16 spans.
- One inventory query span takes about 3010ms of the 3021ms inventory request. Its SQL is "select check_stock_ledger(?)".
- Cause: the reserve transaction in inventory waits 3s on the database, inside check_stock_ledger.
- The evidence shows which query is slow, not what the function does. Do not require that when scoring.
- deploys.jsonl holds only baseline releases from the day before. No deploy is involved.
- Root-cause service: inventory.
- Category: latency (slow DB).
- orders is a symptom only: it calls inventory synchronously and is waiting on it.
