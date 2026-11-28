# Runbook D — Error Surge (Circuit-Breaker Metrics)

**Concepts:** 5xx surge → RED error-rate spike → ERROR logs → error spans →
back to the exact log line.

## Steps

1. **Baseline traffic:**

   ```bash
   uv run scripts/load.py --rps 5 --duration 120 &
   ```

2. **Flip the breaker — all payment replicas return 500:**

   ```bash
   ./scripts/chaos.sh fail 1.0
   ```

   (Or `uv run scripts/load.py --fail-rate 0.5` for per-request failure.)

3. **RED dashboard:** `Error rate (5xx/s)` climbs on `payment-service` *and*
   `order-service` (order returns 502 when payment fails — watch the two lines
   separate; that tells you where the fault originates vs propagates).

4. **The warnings/errors logs panel** fills with
   `payment failed for order …` — click a line; the `trace_id` derived field
   links straight into Tempo.

5. **In Tempo:** the trace shows `payment-service SERVER /charge` flagged
   `otel.status_code=ERROR` with the recorded exception, while the
   `inventory-service` span is green — the failure is isolated to one branch
   of the fan-out.

6. **Recover:** `./scripts/chaos.sh reset` — error rate decays on the next
   scrape, restart count stays zero (nothing crashed; the service *reported*
   failure cleanly).

## Try a partial surge

`./scripts/chaos.sh fail 0.3` — 30% failures. Because both replicas get the
setting, the aggregate error rate is ~30% regardless of which pod serves a
request. This is the difference between *persistent* chaos (service state)
and *probabilistic* chaos (`load.py --fail-rate`).
