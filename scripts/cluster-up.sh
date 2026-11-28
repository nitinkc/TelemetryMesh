#!/usr/bin/env bash
# Create (or reuse) the telemetrymesh k3d cluster.
set -euo pipefail

CLUSTER=telemetrymesh
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

if k3d cluster list | grep -q "^${CLUSTER}"; then
    echo "Cluster '${CLUSTER}' already exists — reusing it."
else
    echo "Creating k3d cluster '${CLUSTER}'..."
    k3d cluster create --config "$ROOT/infra/k3d/cluster.yaml"
fi

kubectl cluster-info
echo "k3d cluster '${CLUSTER}' is ready."
