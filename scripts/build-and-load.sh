#!/usr/bin/env bash
# Build all service images and import them into the k3d cluster.
set -euo pipefail

CLUSTER=telemetrymesh
TAG="${TAG:-dev}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

IMAGES=()
for svc in edge-gateway order-service payment-service inventory-service; do
    img="telemetrymesh/${svc}:${TAG}"
    echo "==> docker build ${img}"
    docker build -f "services/${svc}/Dockerfile" -t "$img" .
    IMAGES+=("$img")
done

echo "==> k3d image import"
k3d image import -c "$CLUSTER" "${IMAGES[@]}"

echo "Done. Imported:"
printf '  %s\n' "${IMAGES[@]}"
