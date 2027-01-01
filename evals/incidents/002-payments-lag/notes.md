# 002-payments-lag: notes

For the scorer only. Never give this file to the agent.

- Window captured: 2026-12-29T06:12:58Z to 2026-12-29T06:15:04Z
- Slack: ConsumerLagHigh on payments, 33s after injection
- Evidence: "orders-topic process" spans and the durationMs on "Order event processed" go from a few ms to about 10s. The database queries inside them stay fast.
- The evidence shows where the time goes, not why. Do not require an underlying reason when scoring.
- Root-cause service: payments.
- Cause: The payments consumer takes about 10s to process each order event, up from a few milliseconds, so orders-topic backs up.
- Category: lag (slow consumer).
- Action: Escalate to the payments owner to find and remove the delay in the order event listener, then confirm the lag drains. Do not roll back (nothing was deployed), add consumers (the topic has one partition) or skip offsets (those orders would go unpaid).

## Expected
- service: payments
- category: lag (slow consumer)
- started_at: 2026-12-29T06:13:59.072Z; passes from 06:13:54.1 to 06:14:14.1
- affected: []
- root_cause field must say: payments takes about 10s per order event, up from a few milliseconds; messages wait in Kafka; why is not known.
- also acceptable: none
- root cause (v3 wording, not scored): From about 06:13:59Z, payments takes about 10s to process each order event instead of a few milliseconds, so messages wait in Kafka; why processing is slow is not recorded.
- must cite: both (a) processing rising to about 10s, from durationMs on "Order event processed" or "orders-topic process" spans, and (b) messages waiting, from a trace's queue wait in Kafka or from payments handling far fewer events than orders creates.
- wrong if it states as fact: the database is slow (payments queries stay under 1ms), Kafka or the network is at fault, orders sent a burst (its rate stays about the same), the consumer stopped or crashed (it keeps processing), or a deploy caused it.
