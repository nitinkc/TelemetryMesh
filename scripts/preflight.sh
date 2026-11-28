#!/usr/bin/env bash
# Verify everything the lab needs before we touch the cluster.
set -uo pipefail

fail=0

check_bin() {
    if command -v "$1" >/dev/null 2>&1; then
        printf "  ok    %-10s %s\n" "$1" "$(command -v "$1")"
    else
        printf "  MISS  %-10s %s\n" "$1" "$2"
        fail=1
    fi
}

echo "Checking required tools:"
check_bin docker  "brew install --cask docker   (and start Docker Desktop)"
check_bin k3d     "brew install k3d"
check_bin kubectl "brew install kubectl"
check_bin helm    "brew install helm"
check_bin uv      "brew install uv  (or: curl -LsSf https://astral.sh/uv/install.sh | sh)"
check_bin python3 "brew install python@3.13"

echo
echo "Checking Docker daemon:"
if docker info >/dev/null 2>&1; then
    echo "  ok    daemon is running"
else
    echo "  MISS  daemon not responding — start Docker Desktop (or colima/orbstack) first"
    fail=1
fi

if [ "$fail" -ne 0 ]; then
    echo
    echo "Preflight failed. Fix the items above and re-run."
    exit 1
fi
echo
echo "Preflight passed."
