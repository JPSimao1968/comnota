# comnota

Chat with your personal notes. Tiny FastAPI + React workshop app. Local embedding retrieval, local LLM via HuggingFace `transformers`, no external services required.

## Quickstart

**Prerequisites** (macOS / Linux / WSL):
- [`uv`](https://docs.astral.sh/uv/) — manages the Python ≥3.11 interpreter for you (no system Python needed)
- [`bun`](https://bun.sh) (`curl -fsSL https://bun.sh/install | bash`)
- `make`, `curl`, `git` (Linux: `sudo apt install -y build-essential curl git unzip`)
- ~5 GB free disk for models (one-time)

```bash
git clone <repo-url> comnota
cd comnota
make start    # one command: set up (one-time, downloads ~3.5 GB models) + run with the REAL local model
```

Open **http://localhost:5173**.

> `make start` = `make setup` (once) + `make dev`. Prefer the two explicit steps? Run them separately — `make setup` to install + download models, then `make dev` each time you want to run.

### Skip the model download (use deterministic stub)

```bash
SKIP_MODEL_DOWNLOAD=1 make setup
FAKE_LLM=1 make dev
```

All endpoints still work; chat answers are a fixed placeholder string.

## Project structure

```
comnota/
├── apps/
│   ├── api/                       # FastAPI backend (Python 3.11+)
│   │   ├── app/
│   │   │   ├── main.py            # FastAPI routes
│   │   │   ├── notes.py           # CRUD over SQLite
│   │   │   ├── tags.py            # #hashtag parsing
│   │   │   ├── chunker.py         # paragraph + sentence chunking
│   │   │   ├── retrieval.py       # sentence-transformer embeddings + cosine similarity
│   │   │   ├── chat.py            # prompt assembly + intent routing (overview vs specific)
│   │   │   ├── llm.py             # TransformersLLM + FakeLLM (stream + sync)
│   │   │   └── db.py              # SQLite schema + connection
│   │   ├── tests/                 # pytest (FAKE_LLM forced via conftest)
│   │   ├── pyproject.toml         # uv project: deps + ruff + ty config
│   │   └── Makefile
│   └── web/                       # rsbuild + React + TypeScript frontend
│       ├── src/
│       │   ├── App.tsx
│       │   ├── api.ts             # fetch helpers + chatStream (SSE consumer)
│       │   ├── theme.ts           # light/dark persistence
│       │   ├── icons.tsx          # inline SVG icons
│       │   ├── index.css          # vanilla CSS, custom-property theming
│       │   └── components/        # Sidebar, ChatThread, ChatComposer, NoteModal, ...
│       ├── rsbuild.config.ts      # dev proxy /api → :8000
│       └── package.json
├── Makefile                       # top-level: setup / dev / api / web / clean
└── README.md
```

## Stack

- **Backend**: FastAPI, SQLite. Pluggable LLM + embedding backends — local (HuggingFace `transformers` Qwen2.5-1.5B + `sentence-transformers` multilingual MiniLM, the default) or **Azure OpenAI** (`LLM_BACKEND=azure` / `EMBEDDING_BACKEND=azure`)
- **Backend tooling**: uv (package manager), ruff (linter + formatter), ty (type checker)
- **Frontend**: React 18, TypeScript, rsbuild, bun
- **Frontend tooling**: ESLint (flat config, react + react-hooks plugins), Prettier
- **Streaming**: Server-Sent Events on `POST /chat/stream`
- **Embedding retrieval**: cosine similarity over all chunks, top-k for specific queries, all-notes for summarization

## Top-level make targets

| Target | What it does |
|---|---|
| `make start` | **Easiest:** set up once (downloads models) + run with the real local model (= `make setup` then `make dev`) |
| `make doctor` | Check prerequisites (auto-installs `bun` and `uv`; Python ≥3.11 is provided by `uv` at `make setup`); reports with emoji |
| `make setup` | `uv sync` Python deps, install bun packages, warm both models |
| `make dev`   | Start API on :8000, wait for `/healthz`, then start web on :5173 |
| `make api`   | API only |
| `make web`   | Web only |
| `make lint` | Run ruff (Python) + ESLint (TS) |
| `make format` | Run ruff format + Prettier |
| `make typecheck` | Run ty (Python) + tsc --noEmit (TS) |
| `make check` | Run all read-only checks: lint + format check + typecheck. Does NOT run tests. |
| `make test` | Run the backend test suite (pytest, FAKE_LLM forced). |
| `make clean` | Wipe `.venv`, `node_modules`, `dist`, SQLite db |

## API surface

| Method | Path | Body | Notes |
|---|---|---|---|
| GET    | `/healthz`           | —              | liveness |
| POST   | `/notes`             | `{title, body}` | extracts `#tags` from body |
| GET    | `/notes`             | —              | newest first |
| GET    | `/notes/{id}`        | —              | 404 if missing |
| DELETE | `/notes/{id}`        | —              | 204 / 404 |
| POST   | `/chat`              | `{question}`    | sync JSON: `{answer, context_note_ids}` |
| POST   | `/chat/stream`       | `{question}`    | SSE stream: `context` → `token` (many) → `done` |

See [apps/api/README.md](apps/api/README.md) for env vars, model overrides, and curl examples.

## Troubleshooting

- **Port 5173 already in use** — macOS/Linux: `lsof -ti:5173 \| xargs kill` (Ubuntu may need `sudo apt install lsof`; or use `fuser -k 5173/tcp`). We use `strictPort: true` so port shifts don't go unnoticed in workshops.
- **Port 8000 already in use** — usually Docker. `lsof -ti:8000 \| xargs kill` (or `fuser -k 8000/tcp` on Linux), or run with a different API port: `PORT=8001 make api` (you'll also need to update the proxy in `apps/web/rsbuild.config.ts`).
- **First `/chat` takes 30 s** — Qwen-1.5B cold-start. `make setup` warms the cache. Subsequent calls reuse the loaded model.
- **Conference wifi too slow for downloads** — run `make setup` ahead of time on home wifi. Models cache in `~/.cache/huggingface/`.
- **Don't want to download anything** — `SKIP_MODEL_DOWNLOAD=1 make setup` then `FAKE_LLM=1 make dev`. App is fully functional with stub responses.
