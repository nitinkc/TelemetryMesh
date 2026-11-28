# edge-gateway

The lab's front door. `services/edge-gateway/src/edge_gateway/main.py`.

**Replicas:** 1 · **Image:** `telemetrymesh/edge-gateway:dev`

## What it does

Generates the root W3C trace context when callers don't supply a
`traceparent`, then forwards checkouts to order-service. Query params (`fail`,
`delay`) are passed through untouched so the load generator can drive chaos
through the front door.

```python
@app.post("/checkout")
async def checkout(request: Request):
    body = await request.json()
    params = dict(request.query_params)
    async with tm.http_client() as client:
        upstream = await client.post(
            f"{ORDER_URL}/checkout", json=body, params=params
        )
    return Response(
        content=upstream.content,
        status_code=upstream.status_code,
        media_type="application/json",
    )
```

The response is proxied byte-for-byte — including upstream status codes — so
a `502` from order-service surfaces at the gateway unchanged. The tracing
middleware adds the `X-Trace-Id` header on the way out.

## Configuration

| Env var | Default | Purpose |
|---|---|---|
| `ORDER_SERVICE_URL` | `http://order-service:8000` | Downstream base URL |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | `http://otelcol.obs.svc.cluster.local:4317` | Set in the manifest |
| `OTEL_SERVICE_NAME` | `edge-gateway` | Resource attribute / Loki label |
| `POD_NAME` / `POD_NAMESPACE` | downward API | Stamped on spans and JSON logs |

## Endpoints

| Endpoint | Purpose |
|---|---|
| `POST /checkout` | Proxy to `order-service` |
| `GET /healthz` | Liveness probe |
| `GET /ready` | Readiness probe |

## Why it exists as a separate hop

It demonstrates the *start* of a trace: the gateway middleware extracts an
incoming `traceparent` if present, otherwise its SERVER span becomes the root.
It also keeps the demo honest — the ingress routes here, not directly to the
orchestrator, so the Tempo waterfall has a realistic edge tier.
