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
