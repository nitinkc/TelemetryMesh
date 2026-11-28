# Architecture

## Telemetry flow

Each FastAPI service calls `tmesh_telemetry.init_telemetry()` at import time
(`libs/telemetry`). That builds, manually:

- **TracerProvider** → `BatchSpanProcessor` → `OTLPSpanExporter` (gRPC :4317)
- **MeterProvider** → `PeriodicExportingMetricReader` → `OTLPMetricExporter`
- **LoggerProvider** → `BatchLogRecordProcessor` → `OTLPLogExporter`, plus a
  `LoggingHandler` on the root logger
- a stdout `StreamHandler` with `JsonFormatter` so `kubectl logs` shows the
  same structured JSON Loki receives

`instrument_app(app)` adds a Starlette middleware that extracts `traceparent`
via `TraceContextTextMapPropagator`, opens a SERVER span, tags the response
with `X-Trace-Id`, and marks ≥500 responses `otel.status_code=ERROR`.

`http_client()` returns an `httpx.AsyncClient` whose event hooks open a CLIENT
span per request and `inject()` the W3C headers — that's the propagation chain
gateway → order → payment/inventory.

`TRACE` is registered as logging level 5 (Python has no built-in), so
`logger.trace(...)` works and flows through both handlers.

## Why the collector does spanmetrics

The OTel Collector `spanmetrics` connector turns every span into `calls_total`
and `duration_*` histograms labeled by service — meaning our RED dashboard is
derived from *traces*, so every series carries the same `service_name` labels
and exemplar trace_ids. Metrics flow to a `prometheus` exporter on :8889,
scraped via the `ServiceMonitor` in `infra/k8s`.

## Pod resource metrics

`kube-prometheus-stack` brings kubelet/cAdvisor scraping + kube-state-metrics
for free, which is what powers the pod-saturation dashboard
(`container_memory_working_set_bytes`, `kube_pod_container_resource_limits`,
restart counts, `last_terminated_reason=OOMKilled`).

## Correlation links (Grafana)

- **Tempo → Loki**: `tracesToLogsV2` runs `{service_name=~".+"} |= "<traceId>"`
- **Loki → Tempo**: `derivedFields` regex pulls `"trace_id":"..."` out of the
  JSON log line and turns it into a Tempo link
- **Prometheus → Tempo**: spanmetrics exemplars + `exemplarTraceIdDestinations`

## Names & endpoints

| thing | value |
|---|---|
| app namespace | `mesh` |
| obs namespace | `obs` |
| OTLP endpoint (pods) | `http://otelcol.obs.svc.cluster.local:4317` |
| gateway (host) | `http://mesh.localtest.me:8080` via Traefik |
| Grafana | `localhost:3000` (port-forward, admin/admin) |
| Tempo API | `localhost:3100` (port-forward) |
| Prometheus | `localhost:9090` (port-forward) |

## Image build

Multi-stage Dockerfile per service: `ghcr.io/astral-sh/uv` builder runs
`uv sync --frozen --no-dev --no-editable --package <svc>` against the
workspace lockfile; the runtime stage is `python:3.13-slim` carrying only the
venv. `scripts/build-and-load.sh` builds all four and `k3d image import`s them
— no registry needed.

## Known weak spots (lab trade-offs)

- **OTel Python logs SDK** (`sdk._logs`) is the least-stable API surface. If
  OTLP log export misbehaves, the stdout JSON is still complete — point a
  promtail/loki scrape at the pods instead.
- **Load-balancer spread**: chaos endpoints hit pods directly via
  `kubectl port-forward` (see `chaos.sh`), because a Service round-robins.
- **memory_limiter** in the collector is sized for lab traffic; under heavy
  locust runs you may see refusals — bump `limit_percentage` or reduce rps.
