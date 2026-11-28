#!/usr/bin/env bash
# Chaos switches for TelemetryMesh.
#
#   ./scripts/chaos.sh leak              memory-leak order-service pod #2 -> OOMKill
#   ./scripts/chaos.sh fail [rate]       payment 500s on ALL replicas (default 1.0)
#   ./scripts/chaos.sh latency [ms]      inventory slow-DB on ALL replicas (default 2500)
#   ./scripts/chaos.sh loglevel LEVEL    switch order-service log level (default DEBUG)
#   ./scripts/chaos.sh reset             fail=0, latency=0, loglevel=INFO
set -euo pipefail

NS=mesh
BASE_PORT=18100

_pf_post() { # $1=pod name, $2=local port, $3=path
    kubectl -n "$NS" port-forward "$1" "$2:8000" >/dev/null 2>&1 &
    local pid=$!
    # give the forward a moment to establish
    for _ in 1 2 3 4 5; do sleep 0.5; curl -sf -o /dev/null "http://localhost:$2/healthz" && break; done
    curl -s -X POST "http://localhost:$2$3"; echo
    kill "$pid" 2>/dev/null || true
    wait "$pid" 2>/dev/null || true
}

_for_each_pod() { # $1=app label, $2=path
    local i=0 pod
    for pod in $(kubectl -n "$NS" get pods -l "app=$1" -o name | sort); do
        echo "-- $pod"
        _pf_post "$pod" $((BASE_PORT + i)) "$2"
        i=$((i + 1))
    done
}

cmd="${1:-help}"

case "$cmd" in
    leak)
        pod=$(kubectl -n "$NS" get pods -l app=order-service -o name | sort | sed -n 2p)
        echo "Triggering memory leak on $pod — watch: kubectl -n $NS get pods -w"
        _pf_post "$pod" "$BASE_PORT" "/chaos/leak-memory"
        ;;
    fail)
        rate="${2:-1.0}"
        _for_each_pod payment-service "/chaos/fail-rate?rate=$rate"
        ;;
    latency)
        ms="${2:-2500}"
        _for_each_pod inventory-service "/chaos/latency?ms=$ms"
        ;;
    loglevel)
        level="${2:-DEBUG}"
        _for_each_pod order-service "/admin/log-level?level=$level"
        ;;
    reset)
        _for_each_pod payment-service "/chaos/fail-rate?rate=0"
        _for_each_pod inventory-service "/chaos/latency?ms=0"
        _for_each_pod order-service "/admin/log-level?level=INFO"
        ;;
    *)
        sed -n '2,9p' "$0"
        ;;
esac
