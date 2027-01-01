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

## Expected
- service: inventory
- category: latency (slow DB)
- started_at: 2026-12-29T10:12:28.962Z; passes from 10:12:24 to 10:12:37
- affected: [orders]
- root_cause field must say: the check_stock_ledger query takes about 3s; that makes inventory's reserve requests slow; why is not known.
- also acceptable: none
- root cause (v3 wording, not scored): From about 10:12:29Z, inventory's "select check_stock_ledger(?)" query takes about 3s, which makes its reserve requests and the orders requests waiting on them slow; why the query is slow is not recorded.
- must cite: a trace or span showing the check_stock_ledger query taking about 3s.
- wrong if it states as fact: locks, a missing index, a bad query plan or an overloaded database (none is recorded), connection pool exhaustion happened (a held connection is a risk, and nothing failed to get one), orders is where it starts, or a deploy caused it.
