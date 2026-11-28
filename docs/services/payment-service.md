# payment-service

Simulates a third-party card processor.
`services/payment-service/src/payment_service/main.py`.

**Replicas:** 2 · **Image:** `telemetrymesh/payment-service:dev`

## What it does

`POST /charge` authorizes a card. The happy path sleeps 20–80 ms (simulated
processor latency) and logs an INFO line; the unhappy path raises a
`RuntimeError`, logs it with `log.exception` (stack trace included in the
JSON `exception` field), and returns **HTTP 500** via `HTTPException`.

The middleware marks any ≥500 response `otel.status_code=ERROR`, so the
payment span shows up red in Tempo *and* feeds the spanmetrics error series —
that's how a raised exception becomes a metric.

## Failure modes — per-request vs persistent

Two ways to break it, deliberately different:

| Mode | How | Behavior |
|---|---|---|
| Per-request | `POST /charge?fail=true` | That request always fails |
| Persistent | `POST /chaos/fail-rate?rate=0.3` | Every request on *that pod* has a 30% chance of failing |

`chaos.sh fail <rate>` port-forwards to **each replica in turn** and posts to
`/chaos/fail-rate`, so `fail 1.0` means every payment pod fails every request.
See [Traffic & chaos](../traffic-and-chaos.md#persistent-vs-per-request-chaos).

## Configuration

| Env var | Default | Purpose |
|---|---|---|
| `OTEL_SERVICE_NAME` | `payment-service` | Resource attribute |
| `_state["fail_rate"]` | `0.0` | In-memory chaos rate (per pod) |

## Endpoints

| Endpoint | Purpose |
|---|---|
| `POST /charge` | Authorize; `?fail=true` forces a 500 |
| `POST /chaos/fail-rate?rate=` | Set persistent failure probability (0.0–1.0) |
| `GET /healthz` / `GET /ready` | Probes |

## What to look for

- Loki: `{service_name="payment-service"}` — `payment failed for order …`
  lines carry `trace_id`, `span_id`, `pod_name`, and a full `exception` trace
- Tempo: `payment-service SERVER /charge` span flagged `ERROR` with the
  recorded `RuntimeError`
- Prometheus: error-rate series climbs on payment *and* order (which maps it
  to a 502) — [Runbook D](../runbooks/error-surge.md)
