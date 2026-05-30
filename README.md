# comnota

A "chat with your notes" workshop app. Write notes, tag them with `#hashtags`, then ask questions — comnota retrieves relevant chunks via BM25 and answers using a local LLM (Ollama).

## Monorepo layout

```
apps/
  api/   — FastAPI backend (Python)
  web/   — rsbuild + React + TypeScript frontend
```

## Quick start

```bash
# Install all dependencies (Python venv + bun packages)
make setup

# Start both API (:8000) and web dev server (:3000) in parallel
make dev
```

The web app proxies `/api/*` requests to the backend automatically in dev mode.

## Individual apps

```bash
# API only
make api

# Web dev server only
make web
```

## Backend details

See [apps/api/README.md](apps/api/README.md) for API routes, Ollama setup, and `FAKE_LLM=1` usage.
