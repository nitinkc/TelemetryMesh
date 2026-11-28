#!/usr/bin/env bash
# Install the observability stack into the `obs` namespace:
#   kube-prometheus-stack (Prometheus + Grafana + cAdvisor)
#   loki (SingleBinary), tempo (single-binary), otel-collector
#
# Pin chart versions by exporting e.g. KPS_VERSION=75.x before running,
# or edit the defaults below after a successful `helm search repo`.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VALUES="$ROOT/infra/helm/values"
NS=obs

# Optional chart pins — set to a version you've verified with `helm search repo`.
KPS_VERSION="${KPS_VERSION:-}"
LOKI_VERSION="${LOKI_VERSION:-}"
TEMPO_VERSION="${TEMPO_VERSION:-}"
OTELCOL_VERSION="${OTELCOL_VERSION:-}"

ver() { [ -n "$1" ] && echo "--version $1"; }

helm repo add prometheus-community https://prometheus-community.github.io/helm-charts >/dev/null
helm repo add grafana https://grafana.github.io/helm-charts >/dev/null
helm repo add open-telemetry https://open-telemetry.github.io/opentelemetry-helm-charts >/dev/null
helm repo update >/dev/null

kubectl apply -f "$ROOT/infra/k8s/namespaces.yaml"

echo "==> kube-prometheus-stack"
helm upgrade --install obs-prom prometheus-community/kube-prometheus-stack \
    -n "$NS" -f "$VALUES/kube-prometheus-stack.yaml" $(ver "$KPS_VERSION") --wait

echo "==> loki"
helm upgrade --install obs-loki grafana/loki \
    -n "$NS" -f "$VALUES/loki.yaml" $(ver "$LOKI_VERSION") --wait

echo "==> tempo"
helm upgrade --install obs-tempo grafana/tempo \
    -n "$NS" -f "$VALUES/tempo.yaml" $(ver "$TEMPO_VERSION") --wait

echo "==> opentelemetry-collector"
helm upgrade --install obs-otelcol open-telemetry/opentelemetry-collector \
    -n "$NS" -f "$VALUES/otel-collector.yaml" $(ver "$OTELCOL_VERSION") --wait

kubectl apply -f "$ROOT/infra/k8s/servicemonitor-otel-collector.yaml"

echo
echo "Observability stack installed. Pods in 'obs':"
kubectl -n "$NS" get pods -o wide
