.PHONY: api web dev setup clean doctor lint format typecheck check

doctor:
	@bash scripts/doctor.sh

api:
	$(MAKE) -C apps/api run

web:
	cd apps/web && bun run dev

dev:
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

setup: doctor
	$(MAKE) -C apps/api setup
	cd apps/web && bun install

lint:
	$(MAKE) -C apps/api lint
	cd apps/web && bun run lint

format:
	$(MAKE) -C apps/api format
	cd apps/web && bun run format

typecheck:
	$(MAKE) -C apps/api typecheck
	cd apps/web && bun run typecheck

check:
	$(MAKE) -C apps/api check
	cd apps/web && bun run check

clean:
	$(MAKE) -C apps/api clean
	rm -rf apps/web/node_modules apps/web/dist
