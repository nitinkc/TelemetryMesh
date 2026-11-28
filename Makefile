.DEFAULT_GOAL := help

CLUSTER  := telemetrymesh
GATEWAY  := http://mesh.localtest.me:8080

.PHONY: help preflight cluster stack build deploy up down forward traffic verify lint docs

help: ## Show this help
	@grep -E '^[a-zA-Z_%-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

preflight: ## Check docker/k3d/kubectl/helm are installed
	./scripts/preflight.sh

cluster: ## Create the k3d cluster
	./scripts/cluster-up.sh

stack: ## Install the LGTM + OTel collector stack via Helm
	./scripts/stack-up.sh

build: ## Build service images and import them into k3d
	./scripts/build-and-load.sh

deploy: ## Apply the mesh namespace manifests + dashboards
	./scripts/deploy.sh

up: preflight cluster stack build deploy ## Bring the whole lab up end-to-end
	@echo "Lab is up. Run 'make forward' in another terminal, then 'make traffic'."

down: ## Delete the k3d cluster (destroys everything)
	k3d cluster delete $(CLUSTER)

forward: ## Port-forward Grafana (:3000) and the gateway (:8080)
	./scripts/port-forward.sh

traffic: ## Send normal traffic to the gateway
	uv run scripts/load.py --url $(GATEWAY)

verify: ## End-to-end observability signal check
	./scripts/verify.sh

lint: ## Ruff lint + format check
	uvx ruff check .

docs: ## Serve the docs site on :8000
	uv run --group docs mkdocs serve
