Baseline prompt v2 (with the symptom sentence), run 2026-12-30 on the recorded alerts.

## ConsumerLagHigh on payments (gpt-6-luna)

**1. What the alert shows**
- `ConsumerLagHigh` is firing at warning severity for `payments`.
- The alert reports 52 messages of lag on `orders-topic`, above the threshold of 10.
- The reported window is 06:13:22–06:14:22 UTC on 2026-12-29.

**2. Likely causes**
1. **Consumer processing slowed or stopped** — medium confidence.
2. **A burst of messages increased the backlog** — low confidence.
3. **Kafka broker or network issues affected consumption** — low confidence.

**3. Missing evidence**
- Lag trend and per-partition lag; consumer throughput, errors, and health.
- Message production rate and recent traffic changes.
- Broker health, rebalances, and consumer connectivity.
- Whether the alert reflects a sustained issue or a brief spike.

**4. What to check next**
- Check consumer group health and throughput, then inspect per-partition lag and rebalances.
- Compare production and consumption rates; review Kafka and network health for the alert window.

