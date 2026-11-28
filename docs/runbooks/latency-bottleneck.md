# Runbook B — Latency Bottleneck → Trace Waterfall

**Concepts:** P99 alert → exemplar jump → span waterfall → the exact hop.

## Steps

1. **Start traffic, then inject the bottleneck:**

   ```bash
   uv run scripts/load.py --rps 5 --duration 120 &
   ./scripts/chaos.sh latency 2500      # all inventory pods: +2.5s
   ```

   (Equivalent: `uv run scripts/load.py --delay-ms 2500` injects per-request.)

2. **Watch the RED dashboard** (`TelemetryMesh — RED Metrics`): P99 climbs to
   ~2.5s within a minute. Error rate stays flat — it's *slow*, not broken.

3. **Jump to a trace:** Grafana → Explore → Tempo → query
   `{service.name="order-service"}`, pick a ~2.5s trace. The waterfall shows:

   ```
   edge-gateway  SERVER POST /checkout        ████████████████ ~2.6s
   order-service SERVER POST /checkout         ███████████████ ~2.55s
   order-service CLIENT /charge                ▪ ~50ms
   order-service CLIENT /reserve?delay=2500    ██████████████ ~2.5s
   inventory     SERVER /reserve               █████████████ ~2.5s  ← culprit
   ```

   Payment and inventory run in parallel (`asyncio.gather`), so the inventory
   span — not the gateway — owns almost all the latency.

4. **Confirm via logs:** click the span → "Logs for this trace" → Loki shows
   `slow query detected: sleeping 2500 ms (simulated lock)` from
   `inventory-service`, with `pod_name` naming the exact replica.

5. **Remediate & verify:** `./scripts/chaos.sh latency 0` → P99 recovers on
   the next scrape interval.

## Why parallel spans matter

Because `/charge` and `/reserve` are children of the same order span started
at ~the same offset, the waterfall immediately separates "slow downstream"
(inventory bar is long) from "serial call chain" — you can't get that from a
log line alone.
