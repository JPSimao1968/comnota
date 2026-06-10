# comnota

A tiny "chat with your notes" backend. Write notes, tag them with `#hashtags`, then ask questions — comnota retrieves relevant chunks via embeddings (semantic similarity) and answers with an LLM. Both the LLM and embedding backends are **pluggable**: run them locally (HuggingFace `transformers` + `sentence-transformers`, the default) or against **Azure OpenAI** (`LLM_BACKEND=azure`, `EMBEDDING_BACKEND=azure`).

## Quick start

```bash
# 1. Install deps with uv, initialise the DB, and pre-download the models (~3.5 GB, one-time)
make setup   # uv sync (incl. the `local` model extra), init DB, warm models
             # SKIP_MODEL_DOWNLOAD=1 make setup → slim install, no torch, no download

# 2. Start the API (port 8000)
make run
```

Requires [`uv`](https://docs.astral.sh/uv/) — installed automatically by `make doctor` at the repo root, or manually via `curl -LsSf https://astral.sh/uv/install.sh | sh`.

The first `make setup` downloads two models into `~/.cache/huggingface/` (one-time):

- **Qwen/Qwen2.5-1.5B-Instruct** (~3 GB) — the chat / answer LLM
- **sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2** (~470 MB) — the embedding model used for semantic retrieval (supports Portuguese and English out of the box)

Subsequent runs reuse the cache — no re-download needed.

## Environment variables

**Backend selection**

| Variable | Default | Description |
|---|---|---|
| `FAKE_LLM` | `0` | `1` → deterministic stub LLM (no model, no API). Highest priority. |
| `LLM_BACKEND` | *(local)* | `azure` → Azure OpenAI chat. Otherwise local `transformers`. |
| `EMBEDDING_BACKEND` | *(local)* | `azure` → Azure OpenAI embeddings; `fake` → deterministic stub (tests); otherwise local `sentence-transformers`. |
| `SKIP_MODEL_DOWNLOAD` | `0` | `1` → `make setup` does a slim install (no `local` extra / torch) and skips warm-up. |

**Local backend (default)**

| Variable | Default | Description |
|---|---|---|
| `LLM_MODEL_ID` | `Qwen/Qwen2.5-1.5B-Instruct` | HuggingFace chat model to load |
| `EMBEDDING_MODEL_ID` | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` | Sentence-transformer embedding model |

**Azure OpenAI backend** (when `LLM_BACKEND=azure` / `EMBEDDING_BACKEND=azure`)

| Variable | Default | Description |
|---|---|---|
| `AZURE_OPENAI_ENDPOINT` | — | e.g. `https://<resource>.openai.azure.com` |
| `AZURE_OPENAI_API_KEY` | — | API key (managed identity is the later hardening step) |
| `AZURE_OPENAI_API_VERSION` | `2024-10-21` | API version |
| `AZURE_OPENAI_CHAT_DEPLOYMENT` | — | chat deployment name (e.g. `gpt-4o-mini`) |
| `AZURE_OPENAI_EMBEDDING_DEPLOYMENT` | — | embedding deployment name (e.g. `text-embedding-3-small`) |

**Static serving**

| Variable | Default | Description |
|---|---|---|
| `WEB_DIST_DIR` | — | If set to a built frontend dir (containing `index.html`), the API serves it at `/` — single-container deploy. |

## Using the fake LLM (no model download required)

Set `FAKE_LLM=1` to bypass the local model entirely and get a deterministic stub response:

```bash
FAKE_LLM=1 make run   # runs: uv run uvicorn app.main:app --reload --port 8000
```

Tests always use `FAKE_LLM=1` **and** `EMBEDDING_BACKEND=fake` automatically via `conftest.py` — so the suite runs torch-free on the slim install.

## CI / iterating without downloading the model

```bash
SKIP_MODEL_DOWNLOAD=1 make setup && make test
```

## Linting, formatting, and type checking

```bash
make lint       # ruff check app tests
make format     # ruff format app tests (+ ruff check --fix)
make typecheck  # ty check app
```

`ty` is Astral's fast type checker (same team as ruff). It's configured leniently in `pyproject.toml` because `transformers` / `sentence-transformers` have limited type stubs. Once stubs improve, rules can be promoted from `"ignore"` to `"warn"` or `"error"`.

Dependencies are managed via `uv` and declared in `pyproject.toml`. Core runtime deps (`fastapi`, `uvicorn`, `httpx`, `openai`) are under `[project.dependencies]`. The local-inference stack (`torch`, `transformers`, `sentence-transformers`) lives in the optional `local` extra (`[project.optional-dependencies] local = [...]`) — install it with `uv sync --extra local` only when running the local backends. `pytest`, `ruff`, and `ty` are under the `dev` extra.

## Changing the model

Override `LLM_MODEL_ID` to use a different instruction-tuned model (keep it ≤1 B params for fast CPU inference):

```bash
LLM_MODEL_ID=Qwen/Qwen2.5-0.5B-Instruct make run
```

## Running tests

```bash
make test   # runs: uv run pytest -q
```

## API

| Method | Path | Body | Response |
|--------|------|------|----------|
| GET | `/healthz` | — | `{"status": "ok"}` |
| POST | `/notes` | `{"title": "...", "body": "..."}` | 201 + note |
| GET | `/notes` | — | list of notes (newest first) |
| GET | `/notes/{id}` | — | single note or 404 |
| DELETE | `/notes/{id}` | — | 204 or 404 |
| POST | `/chat` | `{"question": "..."}` | `{"answer": "...", "context_note_ids": [...]}` |
| POST | `/chat/stream` | `{"question": "..."}` | SSE stream: `data: {"type":"context","context_note_ids":[...]}` → `data: {"type":"token","text":"..."}` (many) → `data: {"type":"done"}` |

### curl examples

```bash
# Health check
curl localhost:8000/healthz

# Create a note
curl -s -X POST localhost:8000/notes \
  -H "Content-Type: application/json" \
  -d '{"title": "Python tips", "body": "Use #python list comprehensions for readability."}'

# List notes
curl localhost:8000/notes

# Get a specific note
curl localhost:8000/notes/1

# Delete a note
curl -X DELETE localhost:8000/notes/1

# Chat (requires the model to be loaded, or set FAKE_LLM=1 for the stub)
curl -s -X POST localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"question": "What are some Python tips?"}'

# Streaming chat (Server-Sent Events)
curl -N -X POST localhost:8000/chat/stream \
  -H "Content-Type: application/json" \
  -d '{"question": "What are some Python tips?"}'
```

## Tags

Tags are extracted automatically from the note body. Any `#word` in the body becomes a tag (lowercase, deduplicated). Example: `"#Python and #python"` → tags: `["python"]`.
