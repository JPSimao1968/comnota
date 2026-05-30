.PHONY: setup run test clean

PORT      ?= 8000
VENV      := .venv
PYTHON    := $(VENV)/bin/python
PIP       := $(VENV)/bin/pip
PYTEST    := $(VENV)/bin/pytest
UVICORN   := $(VENV)/bin/uvicorn
DB_FILE   := comnota.db

setup:
	@if [ ! -d "$(VENV)" ]; then python3 -m venv $(VENV); fi
	$(PIP) install -q -r requirements.txt
	$(PYTHON) -c "from app.db import init_db; init_db()" && echo "DB initialised at $(DB_FILE)"
	@if [ "$(SKIP_MODEL_DOWNLOAD)" != "1" ]; then \
		$(PYTHON) -c "from app.llm import TransformersLLM; from app.retrieval import _get_embedder; TransformersLLM(); _get_embedder()" && echo "models warmed"; \
	else \
		echo "Skipping model download (SKIP_MODEL_DOWNLOAD=1)"; \
	fi

run:
	$(UVICORN) app.main:app --reload --port $(PORT)

test:
	$(PYTEST) -q

clean:
	rm -rf $(VENV) $(DB_FILE)
