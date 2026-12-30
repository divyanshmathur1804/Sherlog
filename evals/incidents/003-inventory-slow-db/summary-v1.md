Baseline prompt v1 (without the symptom sentence), answers posted while the incident was recorded.

## HighLatency on inventory (gpt-6-luna)

**1. What the alert shows**
- `HighLatency` is firing for the `inventory` service, severity `warning`.
- Reported p95 latency is 3.175s, above the 1s threshold.
- The alert covers the minute ending 2026-12-29 10:12:52 UTC.

**2. Likely causes**
These are hypotheses only; the alert doesn’t identify a cause.
1. Slow downstream dependency or database — **low confidence**
2. Increased traffic or resource saturation — **low confidence**
3. Recent deployment or configuration change — **low confidence**

**3. Missing evidence**
- Request volume, latency breakdowns, and affected routes.
- Dependency/database latency and error metrics.
- CPU, memory, thread/connection pool, and queue utilization.
- Deployment or configuration changes around the alert time.

**4. What to check next**
Inspect inventory’s latency and traffic dashboards for the alert window; compare dependency and resource metrics, and review recent changes.

## HighLatency on orders (gpt-6-luna)

**1. What the alert shows**
- `HighLatency` is firing for `orders` at warning severity.
- For the minute ending 2026-12-29 10:13:07 UTC, observed p95 latency was 3.193s, above the 1s threshold.
- The expression excludes `/actuator` URIs and aggregates request-latency buckets by service and bucket boundary.

**2. Likely causes**
1. Slow downstream dependency or database calls — **low confidence**; no dependency timing is provided.
2. Service resource saturation or request queueing — **low confidence**; no resource or traffic data is provided.
3. A slow endpoint or change in request mix — **low confidence**; the alert has no endpoint breakdown.

**3. Missing evidence**
- Request rate, error rate, and latency by endpoint.
- Orders service CPU, memory, concurrency, and queue metrics.
- Database and downstream dependency latency/errors.
- Recent deploys or configuration changes; comparison with baseline.

**4. What to check next**
- Verify the p95 spike in dashboards and inspect per-endpoint latency and traffic.
- Check service saturation, errors, and dependency timings for the same minute.
- Review recent changes and compare with the preceding period.
