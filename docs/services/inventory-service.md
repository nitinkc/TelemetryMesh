# inventory-service

SKU availability + reservation.
`services/inventory-service/src/inventory_service/main.py`.

**Replicas:** 2 · **Image:** `telemetrymesh/inventory-service:dev`

## What it does

`POST /reserve` "acquires a row lock" and reserves stock. An injected delay —
per-request `?delay=<ms>` or the persistent chaos setting — simulates a slow
SQL lock with `asyncio.sleep`, and logs a WARN first:

```python
if delay_ms > 0:
    log.warning("slow query detected: sleeping %d ms (simulated lock)", delay_ms)
    await asyncio.sleep(delay_ms / 1000)
```

The delay never produces an error — responses are still 200 — which is the
whole point: the RED dashboard shows *latency climbing while error rate stays
flat*. It's slow, not broken.

## Latency modes — per-request vs persistent

| Mode | How | Behavior |
|---|---|---|
| Per-request | `POST /reserve?delay=2500` | That request sleeps 2.5 s |
| Persistent | `POST /chaos/latency?ms=2500` | Every request on *that pod* sleeps |

`chaos.sh latency <ms>` posts to **each replica** via port-forward, so the
aggregate latency reflects the setting regardless of which pod serves the
request.

## Configuration

| Env var | Default | Purpose |
|---|---|---|
| `OTEL_SERVICE_NAME` | `inventory-service` | Resource attribute |
| `_state["delay_ms"]` | `0` | In-memory chaos latency (per pod) |

## Endpoints

| Endpoint | Purpose |
|---|---|
| `POST /reserve` | Reserve stock; `?delay=<ms>` adds latency |
| `POST /chaos/latency?ms=` | Set persistent injected delay |
| `GET /healthz` / `GET /ready` | Probes |

## What to look for

- Tempo: `inventory-service SERVER /reserve` — the fat bar in the waterfall;
  because it runs in parallel with `/charge`, its span owns almost all of the
  trace duration — [Runbook B](../runbooks/latency-bottleneck.md)
- Loki: `slow query detected: sleeping 2500 ms (simulated lock)` with the
  `pod_name` of the exact replica
