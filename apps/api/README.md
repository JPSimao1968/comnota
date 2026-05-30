# comnota

A tiny "chat with your notes" backend. Write notes, tag them with `#hashtags`, then ask questions — comnota retrieves relevant chunks via BM25 and answers using a local LLM running in-process via HuggingFace `transformers`.

## Quick start

```bash
# 1. Install deps, initialise the DB, and pre-download the model (~700 MB, one-time)
make setup

# 2. Start the API (port 8000)
make run
```

The first `make setup` downloads **HuggingFaceTB/SmolLM2-360M-Instruct** (~700 MB) into
`~/.cache/huggingface/`.  Subsequent runs reuse the cache — no re-download needed.

## Environment variables

| Variable | Default | Description |
|---|---|---|
| `FAKE_LLM` | `0` | Set to `1` to use the deterministic stub (no model loaded) |
| `LLM_MODEL_ID` | `HuggingFaceTB/SmolLM2-360M-Instruct` | HuggingFace model to load |
| `SKIP_MODEL_DOWNLOAD` | `0` | Set to `1` in `make setup` to skip the warm-up download (useful for CI) |

## Using the fake LLM (no model download required)

Set `FAKE_LLM=1` to bypass the local model entirely and get a deterministic stub response:

```bash
FAKE_LLM=1 make run
```

Tests always use `FAKE_LLM=1` automatically via `conftest.py`.

## CI / iterating without downloading the model

```bash
SKIP_MODEL_DOWNLOAD=1 make setup && make test
```

## Changing the model

Override `LLM_MODEL_ID` to use a different instruction-tuned model (keep it ≤1 B params for fast CPU inference):

```bash
LLM_MODEL_ID=Qwen/Qwen2.5-0.5B-Instruct make run
```

## Running tests

```bash
make test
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
```

## Tags

Tags are extracted automatically from the note body. Any `#word` in the body becomes a tag (lowercase, deduplicated). Example: `"#Python and #python"` → tags: `["python"]`.
