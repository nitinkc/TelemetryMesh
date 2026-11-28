# Telemetry library — `tmesh_telemetry`

The shared manual-OTel wiring every service uses. `libs/telemetry` is a
`uv` workspace package (`tmesh-telemetry`) imported as `tmesh_telemetry`.

**No auto-instrumentation on purpose** — every span, log record, and header
injection is explicit, which makes the lab a good reference for wiring OTel
by hand.

```python
import tmesh_telemetry as tm

tm.init_telemetry("order-service")   # providers + exporters + JSON stdout
app = FastAPI()
tm.instrument_app(app)               # SERVER span middleware
async with tm.http_client() as c:    # CLIENT spans + traceparent injection
    await c.post(...)
```

| Module | Provides |
|---|---|
| `otel.py` | `init_telemetry`, `get_tracer`, `set_log_level` |
| `middleware.py` | `instrument_app` — Starlette SERVER-span middleware |
| `client.py` | `http_client` — traced `httpx.AsyncClient` factory |
| `jsonlog.py` | `JsonFormatter`, `TRACE_LEVEL`, `parse_level` |
| `propagation.py` | `extract_context`, `inject_headers`, `current_trace_id`, `current_traceparent` |

## `init_telemetry(service_name)`

Configures all three signal pipelines manually, exporting OTLP gRPC to the
collector (`:4317`):

- **TracerProvider** → `BatchSpanProcessor` → `OTLPSpanExporter`
- **MeterProvider** → `PeriodicExportingMetricReader` → `OTLPMetricExporter`
- **LoggerProvider** → `BatchLogRecordProcessor` → `OTLPLogExporter`, with an
  OTel `LoggingHandler` attached to the root logger
- a stdout `StreamHandler` with `JsonFormatter`, so `kubectl logs` shows the
  same structured JSON Loki receives

Resource attributes: `service.name`, `service.namespace=telemetrymesh`,
`service.version`, `k8s.pod.name` (from `POD_NAME`), `k8s.namespace.name`.

Environment variables respected: `OTEL_EXPORTER_OTLP_ENDPOINT`,
`OTEL_SERVICE_NAME`, `POD_NAME`, `POD_NAMESPACE`, `LOG_LEVEL`. Idempotent —
safe to call at import time; uvicorn/fastapi loggers are set to `propagate`
so they flow through the same handlers.

## `instrument_app(app)`

Adds `OtelHttpMiddleware` (Starlette `BaseHTTPMiddleware`) which, per request:

1. skips `/healthz` and `/ready` (probe noise stays out of your traces)
2. extracts `traceparent`/`tracestate` via `TraceContextTextMapPropagator`
3. opens a `SERVER` span named `METHOD /path` with `http.request.method`,
   `url.path`, `url.query` attributes
4. records `http.response.status_code`; marks **≥500** `StatusCode.ERROR`
   (and records exceptions on raised errors)
5. stamps the response with `X-Trace-Id` — the header `verify.sh` and the
   runbooks key off

## `http_client()`

Returns an `httpx.AsyncClient` with request/response event hooks:

- **request hook** — starts a `CLIENT` span (`METHOD /path`), attaches it to
  the current context, injects the W3C `traceparent` header into the outgoing
  request
- **response hook** — records `http.response.status_code`, marks **≥400**
  `StatusCode.ERROR`, ends the span, detaches the context token

That's the whole propagation chain: gateway → order → payment/inventory in a
single trace.

## JSON logging

`JsonFormatter` emits one object per line, enriched with the active span
context:

```json
{"timestamp":"…","level":"DEBUG","service.name":"order-service",
 "trace_id":"4bf9…","span_id":"00f0…","message":"parsed payload…",
 "pod_name":"order-service-7f8b9-x1y2","logger":"order_service"}
```

`exception` is appended when `exc_info` is set (`log.exception`). `trace_id`
is what Grafana's Loki `derivedFields` regex turns into a Tempo link —
[observability stack](observability-stack.md#grafana-datasources-correlation-links).

## The custom TRACE level

Python has no built-in TRACE, so the library registers `TRACE_LEVEL = 5`
(below DEBUG) and monkey-patches `logging.Logger.trace`. `parse_level`
accepts `TRACE`/`DEBUG`/`INFO`/`WARN`/`ERROR` names.

## `set_log_level(level)`

Flips the root logger *and* every attached handler (stdout JSON + OTLP) at
runtime — this is what order-service's `POST /admin/log-level` endpoint and
`chaos.sh loglevel` use to change verbosity without restarting pods.

## Propagation helpers

- `extract_context(headers)` → OTel `Context` from inbound HTTP headers
- `inject_headers(headers)` → mutate a dict with `traceparent`/`tracestate`
- `current_traceparent()` → header value for the current span
- `current_trace_id()` → hex trace id for the current span (or `None`)
