#!/usr/bin/env bash
# Port-forward the UIs/APIs you'll actually click on.
#   Grafana    http://localhost:3000  (admin / admin)
#   Tempo API  http://localhost:3100
#   Prometheus http://localhost:9090
# Ctrl-C stops all forwards.
set -euo pipefail

GRAFANA_SVC=$(kubectl -n obs get svc -o name | grep grafana | head -1)
TEMPO_SVC=$(kubectl -n obs get svc -o name | grep -E 'tempo' | grep -v headless | head -1)
PROM_SVC=$(kubectl -n obs get svc -o name | grep -E 'prometheus$' | head -1)

echo "Forwarding:"
echo "  Grafana    http://localhost:3000  (admin/admin)  <- $GRAFANA_SVC"
echo "  Tempo      http://localhost:3100                 <- $TEMPO_SVC"
echo "  Prometheus http://localhost:9090                 <- $PROM_SVC"
echo "(Ctrl-C to stop)"

kubectl -n obs port-forward "$GRAFANA_SVC" 3000:80 >/dev/null 2>&1 &
kubectl -n obs port-forward "$TEMPO_SVC" 3100:3100 >/dev/null 2>&1 &
kubectl -n obs port-forward "$PROM_SVC" 9090:9090 >/dev/null 2>&1 &

trap 'kill $(jobs -p) 2>/dev/null' EXIT
wait
