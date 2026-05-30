# comnota

A tiny "chat with your notes" backend. Write notes, tag them with `#hashtags`, then ask questions — comnota retrieves relevant chunks via BM25 and answers using a local LLM (Ollama).

## Quick start

```bash
# 1. Install deps and initialise the DB
make setup

# 2. Start the API (port 8000)
make run
```

## Using the fake LLM (no Ollama required)

Set `FAKE_LLM=1` to bypass Ollama entirely and get a deterministic stub response:

```bash
FAKE_LLM=1 make run
```

Tests always use `FAKE_LLM=1` automatically via `conftest.py`.

## Using a real LLM (Ollama)

```bash
# Install Ollama: https://ollama.com
ollama serve            # start the daemon
ollama pull llama3.2:1b # pull the model (~700 MB)
make run                # then start comnota normally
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

# Chat (requires FAKE_LLM=1 or a running Ollama)
curl -s -X POST localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"question": "What are some Python tips?"}'
```

## Tags

Tags are extracted automatically from the note body. Any `#word` in the body becomes a tag (lowercase, deduplicated). Example: `"#Python and #python"` → tags: `["python"]`.
