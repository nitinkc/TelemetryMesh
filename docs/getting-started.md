# Getting started

Everything the lab needs, in order. The whole stack uses ~2–2.5 GB RAM inside
the cluster.

## Requirements

| Tool | Install |
|---|---|
| Docker (daemon running) | `brew install --cask docker` |
| k3d | `brew install k3d` |
| kubectl | `brew install kubectl` |
| helm | `brew install helm` |
| uv | `brew install uv` |
| python 3.13 | `brew install python@3.13` |

`./scripts/preflight.sh` (run automatically by `make up`) checks all of these
plus a live Docker daemon.

## Bring it up

```bash
make up          # preflight → k3d cluster → helm stack → build → deploy
```

That single target runs, in order:

1. `preflight` — tool/daemon checks (`scripts/preflight.sh`)
2. `cluster` — create the `telemetrymesh` k3d cluster (`infra/k3d/cluster.yaml`),
   mapping host `:8080` to the Traefik load balancer `:80`
3. `stack` — Helm-install the observability stack into `obs`
   (kube-prometheus-stack, Loki, Tempo, OTel Collector)
4. `build` — docker-build all four service images and `k3d image import` them
   (no registry needed)
5. `deploy` — apply `infra/k8s/`, ship the dashboards as a labeled ConfigMap,
   wait for rollouts

Then, in a second terminal:

```bash
make forward     # Grafana :3000 · Tempo :3100 · Prometheus :9090
make traffic     # 5 rps × 30s of clean checkouts
make verify      # scripted end-to-end check (trace + logs + RED series)
```

## Use it

- **Gateway:** `http://mesh.localtest.me:8080` (Traefik ingress;
  `localtest.me` resolves to `127.0.0.1`, so no `/etc/hosts` edit is needed)
- **Grafana:** `http://localhost:3000` — `admin` / `admin`

Smoke test:

```bash
curl -s -X POST http://mesh.localtest.me:8080/checkout \
     -H 'content-type: application/json' \
     -d '{"customer_id":"u1","sku":"SKU-1","qty":1}' -i
```

Every response carries an `X-Trace-Id` header — paste it into Grafana →
Explore → Tempo to see the full span tree.

## Make targets

| Target | What it does |
|---|---|
| `make up` | Whole lab, end-to-end |
| `make down` | `k3d cluster delete telemetrymesh` (destroys everything) |
| `make build` / `make deploy` | Rebuild images & re-apply manifests |
| `make forward` | Port-forward Grafana/Tempo/Prometheus |
| `make traffic` | 5 rps × 30 s clean checkouts |
| `make verify` | Scripted trace/log/metric checks |
| `make lint` | `ruff check .` |
| `make docs` | Serve this site at `http://127.0.0.1:8000` |

## Troubleshooting

- `uv sync` fails with `invalid peer certificate: UnknownIssuer` (corporate TLS
  proxy) → `export UV_SYSTEM_CERTS=1`
- `k3d` missing → `brew install k3d`
- Host port 8080 already taken → change `ports:` in `infra/k3d/cluster.yaml`
  and update `GATEWAY` in the Makefile
- Dashboards empty → run `make forward` in a second terminal, then
  `make traffic`; batch exporters and scrape intervals need ~30 s

## Teardown

```bash
make down        # deletes the k3d cluster and everything in it
```

## Where to go next

The four [runbooks](runbooks/index.md) are the intended learning path —
each one breaks the lab a different way and walks you through finding it in
logs, metrics, and traces.
