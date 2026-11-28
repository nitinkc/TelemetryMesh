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

Gateway URL: `http://mesh.localtest.me:8080` (no `/etc/hosts` edit needed).

Requirements: Docker running, `k3d`, `kubectl`, `helm`, `uv` — `./scripts/preflight.sh` checks all of them. The stack uses ~2–2.5 GB RAM inside the cluster.

**Troubleshooting:**
- `uv sync` fails with `invalid peer certificate: UnknownIssuer` (corporate TLS proxy) → `export UV_SYSTEM_CERTS=1`
- `k3d` missing → `brew install k3d`
- host port 8080 already taken → change `ports:` in `infra/k3d/cluster.yaml` and update `GATEWAY` in the Makefile

## Make targets

| target | what it does |
|---|---|
| `make up` | whole lab, end-to-end |
| `make down` | `k3d cluster delete telemetrymesh` |
| `make build` / `make deploy` | rebuild images & re-apply manifests |
| `make forward` | port-forward Grafana/Tempo/Prometheus |
| `make traffic` | 5 rps × 30s clean checkouts |
| `make verify` | scripted trace/log/metric checks |
| `make lint` | `ruff check .` |
| `make docs` | serve the docs site on :8000 |

## Chaos switches

```bash
./scripts/chaos.sh leak        # memory-leak order pod #2 → real OOMKill
./scripts/chaos.sh fail 1.0    # payment: 100% HTTP 500 on all replicas
./scripts/chaos.sh latency 2500# inventory: +2.5s on all replicas
./scripts/chaos.sh loglevel DEBUG  # order-service runtime log level
./scripts/chaos.sh reset       # everything back to normal
```

## Docs & scenario runbooks

The full MkDocs site lives in `docs/` — read it in place or serve it with
`make docs` (or `uv run --group docs mkdocs serve`).

- [docs/index.md](docs/index.md) — docs landing page
- [docs/runbooks/log-levels.md](docs/runbooks/log-levels.md) — TRACE→ERROR hierarchy, runtime level switching
- [docs/runbooks/latency-bottleneck.md](docs/runbooks/latency-bottleneck.md) — find a slow span in the waterfall
- [docs/runbooks/oomkill.md](docs/runbooks/oomkill.md) — pod saturation → OOMKill → self-heal
- [docs/runbooks/error-surge.md](docs/runbooks/error-surge.md) — 500s surge, RED metrics, error spans
- [docs/architecture.md](docs/architecture.md) — how it's wired

## Layout

```
libs/telemetry      shared manual-OTel library (JSON logs, W3C propagation,
                    FastAPI middleware, traced httpx client)
services/           edge-gateway, order-service, payment-service, inventory-service
infra/k3d           cluster config          infra/helm/values   stack values
infra/k8s           service manifests + ingress + ServiceMonitor
dashboards/         auto-provisioned Grafana JSON (RED + pod saturation)
scripts/            bring-up, traffic, chaos, verify
diagrams/           4 draw.io diagrams      docs/               MkDocs site
```
