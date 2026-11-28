# Services

Four FastAPI services make up the mesh. All of them share the same pattern:
`tmesh_telemetry.init_telemetry()` at import time, `tm.instrument_app(app)` to
add the tracing middleware, and `tm.http_client()` for traced outbound calls.
Every service exposes `/healthz` and `/ready` for the Kubernetes probes.

| Service | Replicas | Role | Chaos knob |
|---|---|---|---|
| [edge-gateway](edge-gateway.md) | 1 | Front door — generates root trace context, forwards checkouts | — |
| [order-service](order-service.md) | 3 | Orchestrates checkout: calls payment + inventory in parallel | `/chaos/leak-memory` (OOMKill), `/admin/log-level` |
| [payment-service](payment-service.md) | 2 | Simulated card processor | `/chaos/fail-rate` (HTTP 500s) |
| [inventory-service](inventory-service.md) | 2 | SKU availability + reservation | `/chaos/latency` (slow query) |

## Request flow

A checkout fans out like this (`payment` and `inventory` run in parallel via
`asyncio.gather` in order-service):

```text
POST /checkout                      (client → edge-gateway)
  └─ POST /checkout                 (edge-gateway → order-service)
       ├─ POST /charge              (order-service → payment-service)
       └─ POST /reserve             (order-service → inventory-service)
```

Each hop is a `CLIENT` span inside the caller's `SERVER` span, joined into one
trace by the W3C `traceparent` header that `tm.http_client()` injects — see
[Telemetry library](../telemetry-library.md).

## Endpoints

| Service | Endpoint | Purpose |
|---|---|---|
| edge-gateway | `POST /checkout` | Forward body + query params to order-service |
| order-service | `POST /checkout` | Orchestrate payment + inventory; returns `confirmed`, or `502` + `payment_failed` / `inventory_failed` |
| order-service | `POST /admin/log-level?level=` | Switch the root logger level live (TRACE–ERROR) |
| order-service | `POST /chaos/leak-memory` | Leak ~10 MiB / 50 ms until the kernel OOMKills the pod |
| payment-service | `POST /charge` | Authorize a card; `?fail=true` or chaos rate → HTTP 500 |
| payment-service | `POST /chaos/fail-rate?rate=` | Persistent failure probability, 0.0–1.0 |
| inventory-service | `POST /reserve` | Reserve stock; `?delay=<ms>` or chaos latency simulates a slow DB |
| inventory-service | `POST /chaos/latency?ms=` | Persistent injected delay in milliseconds |
| all | `GET /healthz`, `GET /ready` | Liveness / readiness probes |

Query params `fail` and `delay` pass all the way through from the gateway, so
the load generator can drive chaos through the front door — see
[Traffic & chaos](../traffic-and-chaos.md).
