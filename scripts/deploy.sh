#!/usr/bin/env bash
# Deploy the mesh services + ingress, and publish the Grafana dashboards.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"

kubectl apply -f "$ROOT/infra/k8s/"

# Grafana dashboard sidecar: any ConfigMap labelled grafana_dashboard=1 is
# auto-loaded. Ship our dashboards/ dir as one ConfigMap in `obs`.
kubectl -n obs create configmap grafana-dashboards \
    --from-file="$ROOT/dashboards/" \
    --dry-run=client -o yaml \
    | kubectl label --local -f - grafana_dashboard=1 --dry-run=client -o yaml \
    | kubectl apply -f -

echo "Waiting for mesh rollouts..."
kubectl -n mesh rollout status deployment/edge-gateway --timeout=120s
kubectl -n mesh rollout status deployment/order-service --timeout=120s
kubectl -n mesh rollout status deployment/payment-service --timeout=120s
kubectl -n mesh rollout status deployment/inventory-service --timeout=120s

echo
kubectl -n mesh get pods -o wide
echo
echo "Gateway: http://mesh.localtest.me:8080/checkout  (via Traefik ingress)"
echo "Smoke test:"
echo '  curl -s -X POST http://mesh.localtest.me:8080/checkout \'
echo '       -H "content-type: application/json" \'
echo '       -d '"'"'{"customer_id":"u1","sku":"SKU-1","qty":1}'"'"' -i'
