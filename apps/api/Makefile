.DEFAULT_GOAL := help
.PHONY: help setup run test lint format typecheck check clean format-check

PORT ?= 8000
DB_FILE := comnota.db

help: ## Show this help message
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

setup: ## Sync deps via uv, init DB, warm models
	@if [ "$(SKIP_MODEL_DOWNLOAD)" = "1" ]; then \
		uv sync --extra dev; \
	else \
		uv sync --extra dev --extra local; \
	fi
	uv run python -c "from app.db import init_db; init_db()" && echo "DB initialised at $(DB_FILE)"
	@if [ "$(SKIP_MODEL_DOWNLOAD)" != "1" ]; then \
		uv run python -c "from app.llm import TransformersLLM; from app.embeddings import LocalEmbedder; TransformersLLM(); LocalEmbedder()" && echo "models warmed"; \
	else \
		echo "Skipping model download (SKIP_MODEL_DOWNLOAD=1)"; \
	fi

run: ## Start the API (uvicorn --reload on $$PORT, default 8000)
	uv run uvicorn app.main:app --reload --port $(PORT)

test: ## Run pytest suite (FAKE_LLM forced)
	uv run pytest -q -W ignore:Using\ \`httpx\`\ with\ \`starlette.testclient\`\ is\ deprecated

lint: ## ruff check on app/ and tests/
	uv run ruff check app tests

format: ## ruff format + ruff check --fix
	uv run ruff format app tests
	uv run ruff check --fix app tests

typecheck: ## ty check (falls back to mypy)
	uv run ty check app || uv run mypy app

format-check: ## ruff format --check (no mutation)
	uv run ruff format --check app tests
	uv run ruff check app tests

check: ## lint + format-check + typecheck (no tests)
check: lint format-check typecheck

clean: ## Remove .venv, $(DB_FILE), pytest cache, pycache
	rm -rf .venv $(DB_FILE) .pytest_cache __pycache__
