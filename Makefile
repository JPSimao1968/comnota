.PHONY: api web dev setup clean

api:
	$(MAKE) -C apps/api run

web:
	cd apps/web && bun run dev

dev:
	@echo "Starting api on :8000 and web on :3000..."
	@$(MAKE) -j 2 api web

setup:
	$(MAKE) -C apps/api setup
	cd apps/web && bun install

clean:
	$(MAKE) -C apps/api clean
	rm -rf apps/web/node_modules apps/web/dist
