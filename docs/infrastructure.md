# Infrastructure

```text
infra/
├── k3d/cluster.yaml          cluster definition
├── k8s/                      applied with kubectl by scripts/deploy.sh
│   ├── namespaces.yaml       obs + mesh
│   ├── edge-gateway.yaml     Deployment + Service per service (4 files)
│   ├── order-service.yaml
│   ├── payment-service.yaml
│   ├── inventory-service.yaml
│   ├── ingress.yaml          Traefik: mesh.localtest.me → edge-gateway:8000
│   └── servicemonitor-otel-collector.yaml   Prom scrape of otelcol :8889
└── helm/values/              per-chart values for scripts/stack-up.sh
    ├── kube-prometheus-stack.yaml
    ├── loki.yaml
    ├── tempo.yaml
    └── otel-collector.yaml
```

## Cluster — `infra/k3d/cluster.yaml`

Single-server k3d cluster named `telemetrymesh` (k3s + Traefik bundled).
One host port mapping:

```yaml
ports:
  - port: 8080:80          # host :8080 → Traefik load balancer :80
    nodeFilters: [loadbalancer]
```

The ingress host is `mesh.localtest.me`, which resolves to `127.0.0.1` with
no `/etc/hosts` edit. Host port conflict? Change `ports:` here and `GATEWAY`
in the Makefile.

## Namespaces

- `mesh` — the four application services
- `obs` — the entire observability stack (Prometheus/Grafana, Loki, Tempo,
  otelcol)

## Service manifests — common shape

Each `infra/k8s/<svc>.yaml` is a Deployment + ClusterIP Service pair with an
identical template:

```yaml
replicas: 1|2|3                # per service
image: telemetrymesh/<svc>:dev
imagePullPolicy: IfNotPresent  # images come from k3d image import, not a registry
env:
  OTEL_EXPORTER_OTLP_ENDPOINT: http://otelcol.obs.svc.cluster.local:4317
  OTEL_SERVICE_NAME: <svc>
  POD_NAME / POD_NAMESPACE:    # downward API — stamps pod on logs & spans
resources:
  requests: { cpu: 100m, memory: 128Mi }
  limits:   { cpu: 300m, memory: 256Mi }   # the 256Mi the OOMKill demo hits
livenessProbe:  /healthz :8000 (10s)
readinessProbe: /ready   :8000 (5s)
```

Replica counts: edge-gateway ×1, order-service ×3, payment-service ×2,
inventory-service ×2 — enough to show multi-replica pods on the saturation
dashboard and pod-level chaos.

## Ingress

`ingressClassName: traefik`, host `mesh.localtest.me`, path `/` →
`edge-gateway:8000`. One hop of indirection that gives the gateway its own
SERVER span in every trace.

## ServiceMonitor — scraping the collector

Prometheus (from kube-prometheus-stack) is configured with
`serviceMonitorSelectorNilUsesHelmValues: false`, so it picks up **any**
ServiceMonitor in the cluster. `servicemonitor-otel-collector.yaml` targets
the `obs-otelcol` service's `prometheus` port (:8889) every 15 s — that's the
pipeline that lands spanmetrics RED series in Prometheus.

## Helm values

Each file in `infra/helm/values/` is documented in
[Observability stack](observability-stack.md). Chart versions float by
default; pin one with `KPS_VERSION` / `LOKI_VERSION` / `TEMPO_VERSION` /
`OTELCOL_VERSION` env vars before `make stack`.

## Images

Multi-stage Dockerfile per service (identical shape):

```dockerfile
FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim AS builder
COPY pyproject.toml uv.lock .python-version ./
COPY libs ./libs
COPY services/<svc> ./services/<svc>
RUN uv sync --frozen --no-dev --no-editable --package <svc>

FROM python:3.13-slim-bookworm
COPY --from=builder /app/.venv /app/.venv
CMD ["uvicorn", "<svc>.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

The builder resolves against the workspace `uv.lock`; the runtime stage
carries only the venv. `scripts/build-and-load.sh` builds all four and
`k3d image import`s them — no registry involved.

## Scripts — the bring-up pipeline

| Script | `make` target | Role |
|---|---|---|
| `preflight.sh` | `preflight` | Check docker/k3d/kubectl/helm/uv/python3 + daemon |
| `cluster-up.sh` | `cluster` | Create (or reuse) the k3d cluster |
| `stack-up.sh` | `stack` | Helm-install obs stack into `obs` |
| `build-and-load.sh` | `build` | `docker build` ×4 + `k3d image import` (`TAG` env, default `dev`) |
| `deploy.sh` | `deploy` | Apply `infra/k8s/`, ship dashboards ConfigMap, wait for rollouts |
| `port-forward.sh` | `forward` | Grafana :3000 · Tempo :3100 · Prometheus :9090 |
| `chaos.sh` | — | Per-pod chaos switches ([details](traffic-and-chaos.md)) |
| `verify.sh` | `verify` | Trace + logs + RED series end-to-end check |
| `load.py` / `locustfile.py` | `traffic` | Traffic generators ([details](traffic-and-chaos.md)) |

## Python workspace

`uv` workspace with `package = false` at the root; members are `libs/*` and
`services/*`. Each service depends on `tmesh-telemetry` via
`{ workspace = true }`, and `uv sync --frozen --package <svc>` in the
Dockerfile installs just that service's slice of the lockfile.
