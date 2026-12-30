Baseline prompt v2 (with the symptom sentence), run 2026-12-30 on the recorded alerts.

## HighLatency on inventory (gpt-6-luna)

**1. What the alert shows**
- `HighLatency` is firing for `inventory` at warning severity.
- The alert reports p95 HTTP request latency of 3.175s, above the 1s threshold, for the minute ending 2026-12-29 10:12:52 UTC.
- The query excludes `/actuator` URIs and aggregates across `inventory` instances.

**2. Likely causes**
1. Slow requests within `inventory` — **low confidence**; the alert identifies latency but not its cause.
2. A slow downstream dependency — **low confidence**; possible, but no dependency evidence is included.
3. Increased load or constrained resources — **low confidence**; no traffic or resource data is included.

**3. Missing evidence**
- Latency by route, instance, and time; request volume and error rates.
- Inventory resource/saturation metrics and recent deployments or changes.
- Dependency latency/errors and traces for slow requests.
- Histogram bucket data to validate the p95 measurement.

**4. What to check next**
- Break down latency by route and instance; inspect traces for slow requests.
- Compare traffic, errors, and resource metrics over the alert window.
- Check dependency health and recent changes around 10:12 UTC.

## HighLatency on orders (gpt-6-luna)

**1. What the alert shows**
- `HighLatency` is firing for `orders` at warning severity.
- The alert reports p95 request latency of **3.193s**, above the **1s** threshold, for the minute ending 10:13:07 UTC.
- The query uses HTTP server request-duration buckets and excludes `/actuator.*` URIs.

**2. Likely causes**
1. Slow downstream dependency or shared infrastructure affecting `orders` — **low confidence**; the alert doesn’t identify where latency occurs.
2. Increased load or resource contention in `orders` — **low confidence**; no traffic or resource data is included.
3. A change in request mix or a small number of slow routes — **low confidence**; no route-level breakdown is included.

**3. Missing evidence**
- Route-level latency, request volume, and error rates.
- `orders` CPU, memory, saturation, and deployment history.
- Dependency latency/errors and relevant infrastructure metrics.

**4. What to check next**
- Verify the latency increase in dashboards and break it down by route.
- Check recent deployments, traffic changes, and resource saturation.
- Inspect downstream dependency and infrastructure latency for the same window.

