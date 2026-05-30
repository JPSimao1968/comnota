# comnota

A "chat with your notes" workshop app. Write notes, tag them with `#hashtags`, then ask questions — comnota retrieves relevant chunks via BM25 and answers using a local LLM running in-process via HuggingFace `transformers` (no external service required).

## Monorepo layout

```
apps/
  api/   — FastAPI backend (Python)
  web/   — rsbuild + React + TypeScript frontend
```

## Quick start

```bash
# Install all dependencies (Python venv + bun packages) and pre-download the model
make setup

# Start API (:8000) and web dev server (:5173) in parallel
# The API starts first; the web waits for the API healthz endpoint before launching
make dev
```

The first `make setup` for the API will download **HuggingFaceTB/SmolLM2-360M-Instruct**
(~700 MB, one-time) into `~/.cache/huggingface/`.  This is the warm-up step so the first
`/chat` request doesn't have a cold-start delay.

To skip the download (e.g. in CI or when iterating on other parts of the app):

```bash
SKIP_MODEL_DOWNLOAD=1 make setup
```

## Individual apps

```bash
# API only
make api

# Web dev server only
make web
```

## Backend details

See [apps/api/README.md](apps/api/README.md) for API routes, model configuration,
`LLM_MODEL_ID` env var, and `FAKE_LLM=1` usage.
