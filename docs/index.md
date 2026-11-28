# TelemetryMesh — Microservices Observability Lab

A self-contained, laptop-runnable Kubernetes lab that demonstrates the full
observability story end-to-end: **structured JSON logs at every level,
distributed tracing, trace↔log↔metric correlation, multi-replica pod health,
and chaos scenarios** — all free (LGTM stack) and reproducible with `make up`.

```
        [load.py / Locust]
               │
               ▼
   Traefik ingress :8080  (mesh.localtest.me)
               │
               ▼
        edge-gateway (1)  ← generates W3C traceparent if absent
               │
               ▼
        order-service (3) ──┬──→ payment-service (2)   chaos: fail → HTTP 500
                          └──→ inventory-service (2)  chaos: delay → slow DB
               │ OTLP (all pods)
               ▼
        otelcol (OTel Collector)  ← spanmetrics → RED metrics
          ┌─────┼──────┐
          ▼     ▼      ▼
     Prometheus Loki  Tempo
          └─────┼──────┘
                ▼
            Grafana :3000  (admin/admin)
```

## Quickstart

```bash
make up          # preflight → k3d cluster → helm stack → build → deploy
make forward     # terminal 2: Grafana :3000, Tempo :3100, Prometheus :9090
make traffic     # send clean checkouts
make verify      # end-to-end: trace in Tempo + logs in Loki + RED in Prom
```

Gateway URL: `http://mesh.localtest.me:8080` — no `/etc/hosts` edit needed.

Full walkthrough: [Getting started](getting-started.md).

## What's in these docs

| Page | What it covers |
|---|---|
| [Getting started](getting-started.md) | Requirements, bring-up, verify, teardown, troubleshooting |
| [Architecture](architecture.md) | Telemetry flow, spanmetrics, correlation links, known weak spots |
| [Services](services/index.md) | The four FastAPI services and their endpoints |
| [Telemetry library](telemetry-library.md) | `tmesh_telemetry` — the shared manual OTel wiring |
| [Observability stack](observability-stack.md) | LGTM + OTel Collector pipelines, datasources, dashboards |
| [Infrastructure](infrastructure.md) | k3d, Kubernetes manifests, Helm values, image builds |
| [Traffic & chaos](traffic-and-chaos.md) | `load.py`, Locust, and the `chaos.sh` switches |
| [Runbooks](runbooks/index.md) | Four guided incident scenarios (the learning path) |
| [Diagrams](diagrams.md) | The draw.io architecture diagrams |

## Where things live

```
libs/telemetry      shared manual-OTel library (JSON logs, W3C propagation,
                    FastAPI middleware, traced httpx client)
services/           edge-gateway, order-service, payment-service, inventory-service
infra/k3d           cluster config          infra/helm/values   stack values
infra/k8s           service manifests + ingress + ServiceMonitor
dashboards/         auto-provisioned Grafana JSON (RED + pod saturation)
scripts/            bring-up, traffic, chaos, verify
diagrams/           4 draw.io diagrams      docs/               this site
```

## Reading these docs

Every page is plain Markdown with relative links — the `docs/` folder reads
fine directly on disk or in a repository browser. To render it as a site:

```bash
uv run --group docs mkdocs serve    # http://127.0.0.1:8000
```
