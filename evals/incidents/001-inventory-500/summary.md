Baseline prompt v2 (with the symptom sentence), run 2026-12-30 on the recorded alerts.

## HighErrorRate on orders (gpt-6-luna)

1. **What the alert shows**
   - `HighErrorRate` is firing for `orders` at critical severity.
   - It reports a 5xx rate of 51.59% over the minute ending 06:07:37 UTC, above the 5% threshold.
   - The metric excludes `/actuator` URIs.

2. **Likely causes**
   - Application or dependency failures affecting requests — **low confidence**; the alert cannot distinguish them.
   - A recent deployment or configuration change — **low confidence**; no change data is included.

3. **Missing evidence**
   - Error logs and traces for affected requests; breakdown by endpoint and status code.
   - Dependency health and error rates, plus deploy/configuration history.
   - Request volume and whether other services show a matching spike.

4. **What to check next**
   - Inspect `orders` logs and traces for the alert window; identify failing endpoints and error patterns.
   - Check dependency metrics and recent changes, then compare error rates across services.

## HighErrorRate on inventory (gpt-6-luna)

**1. What the alert shows**
- `HighErrorRate` is firing for `inventory` with critical severity.
- For 06:06:37–06:07:37 UTC, the reported 5xx rate is 54.35%, above the 5% threshold.
- The alert query excludes `/actuator*` URIs.

**2. Likely causes**
1. A problem in an upstream dependency or shared service affecting inventory requests — **low confidence**; no dependency data is included.
2. An inventory deployment, configuration, or code issue — **low confidence**; no change history or logs are included.
3. A traffic or measurement anomaly, including low request volume — **low confidence**; request counts aren’t shown.

**3. Missing evidence**
- Request volume and 5xx counts, broken down by status code, route, and instance.
- Inventory logs/traces and dependency health during the alert window.
- Recent deployments/configuration changes and comparison with baseline.

**4. What to check next**
- Verify the error rate and request volume from raw metrics.
- Inspect inventory logs/traces for failing routes and upstream calls.
- Check dependency health and recent changes around 06:06 UTC.

