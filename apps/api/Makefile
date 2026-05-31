.PHONY: setup run test lint format typecheck check clean

PORT ?= 8000
DB_FILE := comnota.db

setup:
	uv sync --extra dev
	uv run python -c "from app.db import init_db; init_db()" && echo "DB initialised at $(DB_FILE)"
	@if [ "$(SKIP_MODEL_DOWNLOAD)" != "1" ]; then \
		uv run python -c "from app.llm import TransformersLLM; from app.retrieval import _get_embedder; TransformersLLM(); _get_embedder()" && echo "models warmed"; \
	else \
		echo "Skipping model download (SKIP_MODEL_DOWNLOAD=1)"; \
	fi

run:
	uv run uvicorn app.main:app --reload --port $(PORT)

test:
	uv run pytest -q -W ignore:Using\ \`httpx\`\ with\ \`starlette.testclient\`\ is\ deprecated

lint:
	uv run ruff check app tests

format:
	uv run ruff format app tests
	uv run ruff check --fix app tests

typecheck:
	uv run ty check app || uv run mypy app

format-check:
	uv run ruff format --check app tests
	uv run ruff check app tests

check: lint format-check typecheck test

clean:
	rm -rf .venv $(DB_FILE) .pytest_cache __pycache__
