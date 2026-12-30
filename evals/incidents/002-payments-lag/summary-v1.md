Baseline prompt v1 (without the symptom sentence), answers posted while the incident was recorded.

## ConsumerLagHigh on payments (gpt-6-luna)

### 1. What the alert shows
- `ConsumerLagHigh` is firing for payments (`warning`).
- Lag is 52 messages on `orders-topic`, above the threshold of 10.
- The alert started at 06:14:22 UTC; its window is 06:13:22–06:14:22 UTC.

### 2. Likely causes
1. Consumers are processing more slowly or are unavailable — **low confidence**.
2. Message production temporarily increased — **low confidence**.

### 3. Missing evidence
Consumer health and throughput, message production rate, and lag history are needed to distinguish these causes.

### 4. What to check next
Check payments consumer-group status, processing rate, and recent restarts/errors; compare incoming message rate and lag over time.
