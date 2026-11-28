# Observability stack

The LGTM stack runs in the `obs` namespace, installed by
`scripts/stack-up.sh` from the Helm values in `infra/helm/values/`.

| Component | Chart | Mode | Storage |
|---|---|---|---|
| Prometheus + Grafana + cAdvisor | `prometheus-community/kube-prometheus-stack` (release `obs-prom`) | full stack, alertmanager off | 2 d retention |
| Loki | `grafana/loki` (release `obs-loki`) | SingleBinary | filesystem, 72 h retention |
| Tempo | `grafana/tempo` (release `obs-tempo`) | single-binary | local, 24 h retention |
| OTel Collector | `open-telemetry/opentelemetry-collector` (release `obs-otelcol`, name `otelcol`) | Deployment, 1 replica | — |

Everything is persistence-free (`persistence.enabled: false`) — this is a
disposable lab, not a durable store.

## Collector pipelines

The collector (`infra/helm/values/otel-collector.yaml`,
`otel/opentelemetry-collector-contrib` image) is the hub. Every pod exports
OTLP gRPC to `otelcol.obs.svc.cluster.local:4317`:

```text
           receivers
              otlp (:4317 grpc / :4318 http)
                 │
   processors: memory_limiter → batch
                 │
   ┌─────────────┼──────────────────┬──────────────┐
   ▼             ▼                  ▼              ▼
traces       metrics           metrics/       logs
 → otlp/tempo  → prometheus    spanmetrics     → otlphttp/loki
 → spanmetrics                    ↓             → debug
                              → prometheus
```

### `spanmetrics` connector — metrics derived from traces

Spans feed the `spanmetrics` connector, which emits `calls_total` counters
and `duration` histograms labeled per service:

- buckets: `25ms … 10s` (explicit)
- dimensions: `http.request.method`, `http.response.status_code`
- **exemplars enabled** — every metric datapoint links back to a real
  trace_id, which powers the Prometheus → Tempo jump in Grafana

The RED dashboard is therefore derived from *traces* — every series carries
the same `service_name` label as the spans that produced it.

### Prometheus exporter

Exposes `:8889` (`resource_to_telemetry_conversion` on, so resource
attributes become metric labels). Scraped every 15 s via the
`ServiceMonitor` in `infra/k8s/servicemonitor-otel-collector.yaml`.

The `memory_limiter` (75% + 25% spike of the 384 Mi limit) is sized for lab
traffic — under heavy Locust runs you may see refusals; bump
`limit_percentage` or reduce rps.

## Pod resource metrics

`kube-prometheus-stack` brings kubelet/cAdvisor scraping and
kube-state-metrics for free — that powers the pod-saturation dashboard
(`container_memory_working_set_bytes`, `kube_pod_container_resource_limits`,
restart counts, `last_terminated_reason=OOMKilled`).

## Grafana datasources & correlation links

Grafana gets three fixed-UID datasources (the fixed UIDs let the dashboard
JSON reference them deterministically). `Prometheus` comes from the chart's
built-in datasource (uid `prometheus`) with `exemplarTraceIdDestinations`
set via `grafana.sidecar.datasources`; `Loki` and `Tempo` come from
`additionalDataSources`:

| Datasource | UID | Correlation config |
|---|---|---|
| `Prometheus` (built-in) | `prometheus` | `exemplarTraceIdDestinations` → Tempo |
| `Loki` | `loki` | `derivedFields` regex pulls `"trace_id":"…"` out of JSON log lines → Tempo link |
| `Tempo` | `tempo` | `tracesToLogsV2` → `{service_name=~".+"} \|= "<traceId>"` in Loki; `tracesToMetrics` + `serviceMap` → Prometheus |

So every jump works both directions:

- **Tempo span → Loki** "Logs for this trace" — filters on the trace id
- **Loki line → Tempo** — click the `trace_id` derived field
- **Prometheus datapoint → Tempo** — exemplar tooltips on RED panels

## Dashboards

Shipped as ConfigMaps labeled `grafana_dashboard=1` by `scripts/deploy.sh`;
Grafana's sidecar auto-loads them.

| Dashboard | Panels |
|---|---|
| **TelemetryMesh — RED Metrics** (`dashboards/telemetrymesh-red.json`) | Request rate · Error rate (5xx/s) · Latency quantiles · Warnings & errors (Loki, trace_id-linked) |
| **TelemetryMesh — Pod Saturation** (`dashboards/telemetrymesh-pods.json`) | Memory working set vs 256Mi limit · CPU vs 300m limit · Container restarts · Last terminated reason = OOMKilled |

## Access

`make forward` port-forwards: Grafana `localhost:3000` (admin/admin) · Tempo
`localhost:3100` · Prometheus `localhost:9090`.
