## HighLatency on inventory (gpt-6-luna)

1. **What the alert shows:** `HighLatency` is firing for the inventory service at warning severity. Over 06:01:22–06:02:22 UTC, reported p95 request latency was 3.143s, above the 1s threshold. The query excludes `/actuator` URIs. No labels are provided.

2. **Likely causes:**
   - Increased request load or slow request paths — **low confidence**.
   - Slow downstream dependency or database — **low confidence**.
   - Resource saturation or a recent change — **low confidence**.

3. **Missing evidence:** Request rate and error rate; endpoint-level latency; dependency timings; CPU, memory, and saturation metrics; deployment/change history; longer-term latency and alert history.

4. **What to check next:** Verify the latency trend and request volume; break latency down by route; inspect dependency and database timings, service resource metrics, and recent deployments.

## HighLatency on orders (gpt-6-luna)

**1. What the alert shows**
- `HighLatency` is firing for `orders` at warning severity.
- Reported p95 request latency is 3.181 seconds, above the 1-second threshold, for the minute ending 2026-12-29 06:02:37 UTC.
- The query excludes `/actuator` URIs.

**2. Likely causes**
The alert alone doesn’t identify a cause. Plausible hypotheses, all **low confidence**:
1. Slow downstream dependency or database calls.
2. Increased load or resource contention.
3. A change or issue affecting a subset of orders requests.

**3. Missing evidence**
Request volume and latency trends; error rates; CPU, memory, and saturation; dependency/database latency; affected routes; recent deployments or configuration changes.

**4. What to check next**
Compare p95 and traffic with the preceding period; inspect route-level latency and errors; check service and dependency health; review recent changes around the alert start time.

