.DEFAULT_GOAL := help
.PHONY: help api web dev start setup clean doctor lint format typecheck check test

help: ## Show this help message
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

doctor: ## Check prerequisites; auto-install bun/uv/python@3.11 (macOS) where safe
	@bash scripts/doctor.sh

api: ## Run API only (port 8000)
	$(MAKE) -C apps/api run

web: ## Run web dev server only (port 5173)
	cd apps/web && bun run dev

dev: ## Start API on :8000, wait for healthz, then start web on :5173
	@bash -c 'set -e; \
		echo "Starting API on :8000..."; \
		($(MAKE) -C apps/api run) & \
		API_PID=$$!; \
		trap "kill $$API_PID 2>/dev/null || true" EXIT; \
		echo "Waiting for API healthz..."; \
		for i in $$(seq 1 60); do \
			if curl -sf http://localhost:8000/healthz > /dev/null 2>&1; then \
				echo "API ready after $$i second(s)."; \
				break; \
			fi; \
			if [ $$i -eq 60 ]; then \
				echo "ERROR: API did not come up on :8000 within 60s"; \
				exit 1; \
			fi; \
			sleep 1; \
		done; \
		echo "Starting web on :5173..."; \
		cd apps/web && bun run dev'

start: ## Easiest path — set up once (downloads models), then run with REAL local models
start: setup dev

setup: ## Run doctor, install Python + bun deps, warm both models
setup: doctor
	$(MAKE) -C apps/api setup
	cd apps/web && bun install

lint: ## Run ruff (Python) + ESLint (TS)
	$(MAKE) -C apps/api lint
	cd apps/web && bun run lint

format: ## Run ruff format + Prettier
	$(MAKE) -C apps/api format
	cd apps/web && bun run format

typecheck: ## Run ty/mypy (Python) + tsc --noEmit (TS)
	$(MAKE) -C apps/api typecheck
	cd apps/web && bun run typecheck

check: ## Run all read-only checks: lint + format-check + typecheck (no tests)
	$(MAKE) -C apps/api check
	cd apps/web && bun run check

test: ## Run backend test suite (pytest, FAKE_LLM forced)
	$(MAKE) -C apps/api test

clean: ## Wipe venv, node_modules, dist, SQLite db
	$(MAKE) -C apps/api clean
	rm -rf apps/web/node_modules apps/web/dist
