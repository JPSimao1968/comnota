# comnota — Agentic Development Workshop

A hands-on guide to building software *with a coding agent*. You will run a real app
locally, then practice the loop that matters in day-to-day agentic work:

> **file a GitHub issue → point your agent at it → plan → implement → verify → conventional commit → push → pull request → (finally) deploy to Azure.**

This guide is written for two readers at once:

- **Developers** — every step has the *why* next to the *what*.
- **Coding agents** — every command is literal and copy-pasteable.

If you are an agent reading this: follow the steps in order, run the verification
command after each phase, and do not skip the "verify" gates.

---

## What you'll build with

**comnota** is a tiny "chat with your notes" app:

- **Backend** (`apps/api`) — Python 3.11 + FastAPI, SQLite storage, semantic retrieval
  over note chunks (sentence-transformer embeddings), answered by a local LLM
  (Qwen2.5-1.5B via HuggingFace `transformers`).
- **Frontend** (`apps/web`) — React 18 + TypeScript, served by rsbuild, talks to the
  API (including a streaming chat endpoint over Server-Sent Events).

You don't need to understand the ML internals to do this workshop. You need to get it
running, then change it with an agent.

---

## The workshop arc

| Phase | You do | You practice |
|---|---|---|
| **0. Setup** | Get the app running locally | Environment, dependencies, tooling |
| **1. Fix a bug** | Find a planted bug, file an issue, fix it with an agent | Debugging + issues + conventional commits |
| **2. Build a feature** | Pick any feature, propose it as an issue, build it | Design + planning + implementation with an agent |
| **3. Push & PR** | Open a pull request for review | Branch hygiene, PR workflow |
| **4. Deploy to Azure** | Ship it live | Containerizing + cloud deploy |

Tasks 1 and 2 use the **exact same loop**. Learn it once, repeat it.

---

## 0. Setup

> **You are on Windows + WSL (Ubuntu/Debian).** Run *everything* below inside your **WSL
> Ubuntu terminal** — not PowerShell or CMD. Two rules that save pain:
> - **Keep the project in your Linux home** (`~/comnota`), **never** under `/mnt/c/...`.
>   The Linux filesystem is far faster and avoids CRLF line-ending bugs that break the
>   shell scripts and `make` targets.
> - Set Git to keep Unix line endings once: `git config --global core.autocrlf input`.
>
> `localhost` is shared between Windows and WSL2, so you still open the app in your
> Windows browser at `http://localhost:5173` — it just works.

### 0.1 Prerequisites

Install these **before** the session (downloads are large; conference wifi is slow). All
commands run inside your **WSL Ubuntu** shell:

| Tool | Why | Install (Ubuntu / WSL) |
|---|---|---|
| build tools | `make`, `curl`, `git`, `unzip`, compilers | `sudo apt update && sudo apt install -y build-essential curl git unzip` |
| `uv` | Python package manager — **also provides Python ≥3.11 for you** | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| `bun` | Frontend package manager / dev server | `curl -fsSL https://bun.sh/install \| bash` |
| **`gh`** (GitHub CLI) | File issues + open PRs from the terminal | `sudo apt install gh` — if not found, use [GitHub's apt repo](https://github.com/cli/cli/blob/trunk/docs/install_linux.md) |
| A **coding agent** | Does the actual work with you | Any agent that can read files, run commands, and edit code |
| `az` (Azure CLI) | **Phase 4 only** — deploy | `curl -sL https://aka.ms/InstallAzureCLIDeb \| sudo bash` |
| ~5 GB free disk | Model weights (one-time), on the WSL Linux disk | — |

After running the `curl` installers for `uv` and `bun`, open a new shell or
`source ~/.bashrc` so they land on your `PATH`.

> **No system Python needed.** `uv` downloads and manages a Python ≥3.11 interpreter
> during `make setup` (next steps), so you don't install Python yourself. `make doctor`
> auto-installs `bun` and `uv` if absent (both OSes), but never `gh` or `az` — install
> those from the table above.

### 0.2 Authenticate the GitHub CLI

```bash
gh auth login        # choose: GitHub.com → HTTPS → "Login with a web browser"
gh auth status       # verify: should show you logged in
```

> In WSL the browser may not open on its own. `gh` prints a **one-time code** and a URL —
> open the URL in your Windows browser, paste the code, done.

### 0.3 Fork the repository, then clone *your fork*

Each attendee works on **their own fork**. That gives you a repository you can file
issues on and open pull requests against without needing write access to anyone else's
repo — and a clean room where your mistakes are only yours.

```bash
# Fork into your account and clone it in one step (gh does both):
gh repo fork <org>/comnota --clone

cd comnota

# Confirm your remotes: `origin` is your fork, `upstream` is the source repo.
git remote -v
```

> Replace `<org>/comnota` with the repository you were given. If you already cloned the
> source repo directly, run `gh repo fork --remote` from inside it to add your fork as
> `origin`.

### 0.4 Install dependencies and warm the models

> **Shortcut:** `make start` does this section **and** §0.5 in one command — set up (one-time, downloads the models) then run with the **real local model**. The steps below are the explicit equivalent (`make setup`, then `make dev` in §0.5).

```bash
make setup
```

This runs `make doctor`, installs Python deps with `uv`, installs frontend deps with
`bun`, initializes the SQLite database, and downloads two models into
`~/.cache/huggingface/` (one-time, ~3.5 GB total, ~5 min):

- `Qwen/Qwen2.5-1.5B-Instruct` (~3 GB) — the chat LLM
- `paraphrase-multilingual-MiniLM-L12-v2` (~470 MB) — the embedding model (PT + EN)

**No time / no bandwidth for the download?** Use the deterministic stub instead — the
whole app still works, chat just returns a fixed placeholder string:

```bash
SKIP_MODEL_DOWNLOAD=1 make setup
FAKE_LLM=1 make dev          # note the FAKE_LLM=1 prefix on dev, not just setup
```

### 0.5 Run it

```bash
make dev
```

Starts the API on `:8000`, waits for its health check, then starts the web app on
`:5173`. Open **http://localhost:5173**.

### 0.6 Verify setup (do not skip)

You are set up correctly when **all three** pass:

```bash
# 1. API is alive
curl -s localhost:8000/healthz          # → {"status":"ok"}

# 2. Quality gate is green (lint + format-check + typecheck, no tests)
make check

# 3. Tests pass (backend, runs with FAKE_LLM)
make test
```

Then in the browser: create a note, type a question in the chat, and confirm you get an
answer (a real one if models are loaded; the `[FakeLLM]` placeholder if you used the
stub). The first real `/chat` can take ~30 s while Qwen warms up — this is expected.

> **Troubleshooting** lives in the root [`README.md`](../README.md#troubleshooting)
> (port conflicts, cold-start latency, wifi). Check there first.

---

## The agentic loop (read once, reuse for every task)

```
┌──────────────────────────────────────────────────────────────────────┐
│  1. Describe the work as a GitHub issue        gh issue create          │
│  2. Branch off main                            git switch -c <branch>   │
│  3. Point your agent at the issue              "read issue #N and ..."   │
│  4. Agent plans, then implements                                        │
│  5. VERIFY — run the checks, see them pass     make check && make test  │
│  6. Conventional commit, referencing the issue  fix: ...  Closes #N     │
│  7. Push your branch                           git push -u origin HEAD  │
│  8. Open a pull request                        gh pr create             │
└──────────────────────────────────────────────────────────────────────┘
```

Two rules that make agentic work reliable:

1. **The issue is the contract.** A vague issue gives a vague result. Spell out the
   expected behavior so both you and the agent can tell when it's done.
2. **Verify before you claim done.** Step 5 is not optional. "The agent said it's fixed"
   is not evidence — a passing `make check && make test` is.

### Conventional Commits — quick reference

Format: `type(optional-scope): summary` — imperative mood, lowercase, ≤ ~50 chars.

| Type | Use for |
|---|---|
| `fix` | A bug fix |
| `feat` | A new feature |
| `docs` | Documentation only |
| `refactor` | Code change that neither fixes a bug nor adds a feature |
| `test` | Adding or fixing tests |
| `chore` | Tooling, deps, config |

Reference the issue in the commit body or footer so GitHub links — and **auto-closes** —
it when the commit lands on the default branch:

```
fix(retrieval): return empty list for blank query

The retriever raised on an empty question instead of returning no context.

Closes #12
```

Closing keywords GitHub understands: `Closes`, `Fixes`, `Resolves` (+ `#N`). Put them in
the **PR description** or the **commit** — both work.

---

## Task 1 — Find and fix a bug

**Goal:** experience the full debugging loop with an agent — reproduce, isolate, file,
fix, verify, commit.

<!-- ─────────────────────────────────────────────────────────────────────────
     🐛 BUG BRIEF  — TO BE FILLED IN DURING THE SESSION
     ─────────────────────────────────────────────────────────────────────────
     Facilitator: replace this block with the bug description before the workshop.
     Keep it to: symptom (what the user sees), repro steps, and expected behavior.
     Do NOT reveal the root cause or the file — finding it is the exercise.
─────────────────────────────────────────────────────────────────────────── -->

> ### 🐛 Bug brief *(placeholder)*
>
> **Symptom:** _TODO — what goes wrong, from the user's point of view._
>
> **Steps to reproduce:**
> 1. _TODO_
> 2. _TODO_
>
> **Expected behavior:** _TODO — what should happen instead._
>
> **Out of scope:** _TODO — anything attendees should not touch._

### Steps

1. **Reproduce it yourself first.** Run the app, follow the repro steps, and watch it
   fail. You can't confirm a fix for a bug you've never seen.

2. **File the issue.** Describe the symptom, repro, and expected behavior — not a guess
   at the cause.

   ```bash
   gh issue create \
     --title "Bug: <short symptom>" \
     --body "**Symptom:** ...
   **Repro:**
   1. ...
   2. ...
   **Expected:** ..." \
     --label bug
   ```

   Note the issue number it prints (e.g. `#12`).

3. **Branch.**

   ```bash
   git switch -c fix/<short-slug>
   ```

4. **Hand it to your agent.** Give it the issue, not the answer. Example prompt:

   > Read GitHub issue #12 (`gh issue view 12`). Reproduce the bug, find the root cause
   > in the codebase, and propose a minimal fix. Show me the diff before applying it.

   Let the agent investigate. A good agent will locate the failing code, explain *why*
   it fails, and keep the fix small.

5. **Verify.** The fix is real only when the checks are green **and** the original repro
   no longer fails:

   ```bash
   make check && make test
   ```

   If the bug had no test that would have caught it, add one — that's how you prove it
   stays fixed.

6. **Commit (Conventional).**

   ```bash
   git add -A
   git commit -m "fix: <what you fixed>" -m "Closes #12"
   ```

7. **Push & open a PR** — see [Task 3](#task-3--push--open-a-pull-request).

---

## Task 2 — Build a feature (your choice)

**Goal:** the same loop, but creative. You are **free to build any feature you want** in
the time available. Smaller and finished beats big and broken — scope it to what you can
verify before the session ends.

### Seed ideas (pick one, or invent your own)

- **Edit / update a note** — there's create, list, delete, but no update. Add `PUT
  /notes/{id}` and an edit button in the UI.
- **Filter notes by tag** — tags are already extracted; add a sidebar filter that shows
  only notes with a chosen `#tag`.
- **Export notes** — a button / endpoint that downloads all notes as Markdown or JSON.
- **Render note bodies as Markdown** — notes are plain text today; render `**bold**`,
  lists, and links in the note view.
- **Full-text search** — a search box that filters notes by a substring in title or body.

> Heads-up: the **Azure OpenAI backends already exist** in the codebase
> (`LLM_BACKEND=azure` / `EMBEDDING_BACKEND=azure`, in `app/llm.py` and `app/embeddings.py`),
> so that's not an open feature — and it means the Phase 4 deploy only wires env vars, no
> code change.

### Steps

1. **Propose it as an issue.** Describe the feature as user-facing behavior — what it
   does, not how to build it.

   ```bash
   gh issue create \
     --title "Feature: <name>" \
     --body "**What:** ...
   **Why:** ...
   **Acceptance criteria:**
   - [ ] ...
   - [ ] ..." \
     --label enhancement
   ```

2. **Branch.**

   ```bash
   git switch -c feat/<short-slug>
   ```

3. **Have your agent design and plan first, then implement.** Don't jump to code. Example
   prompt:

   > Read issue #N (`gh issue view N`). Before writing code, propose a short design: which
   > files change, the API/UI shape, and how we'll verify it. Wait for my OK, then
   > implement it test-first.

   Reviewing the plan *before* implementation is where you catch wrong turns cheaply.

4. **Verify.** Same gate, plus exercise the new behavior yourself in the browser / via
   `curl`:

   ```bash
   make check && make test
   ```

   New behavior should have a test. If you added an endpoint, add a test for it.

5. **Commit (Conventional).**

   ```bash
   git add -A
   git commit -m "feat: <feature name>" -m "Closes #N"
   ```

6. **Push & open a PR** — next section.

---

## Task 3 — Push & open a pull request

Pushing to your fork and opening a PR is how the work becomes reviewable.

```bash
# Push your branch and set upstream
git push -u origin HEAD

# Open a PR. --fill uses your commits for the title/body;
# add "Closes #N" so merging the PR closes the issue.
gh pr create --fill --body "Closes #N"

# Watch it / open in browser
gh pr view --web
```

**PR hygiene for this workshop:**

- One branch per task (`fix/...`, `feat/...`). Don't mix a bug fix and a feature in one
  PR.
- The PR description should let a reviewer understand *what changed and why* without
  reading every line.
- Make CI / checks green before requesting review. If a reviewer (human or agent) leaves
  comments, address them on the same branch and push again — the PR updates
  automatically.
- Merge when approved. Because of `Closes #N`, the issue closes itself on merge.

> Working solo? You can still review your own PR, then `gh pr merge --squash`. The point
> is to *practice the workflow*, not to need a second person.

---

## Task 4 — Deploy to Azure

> **Status: skeleton.** This section is the agreed strategy and the shape of the steps.
> The exact `az` commands, resource names, and gotchas get filled in when we deploy
> together, live, and document precisely what actually worked. Treat the commands below
> as the *plan*, not the verified script.

### Why Azure OpenAI (and why the code is already ready)

Run locally, the LLM **and** embeddings use `torch` (`transformers` + `sentence-transformers`,
a ~3.5 GB download) — great for a laptop, a poor fit for a small cloud container (huge
image, slow CPU inference, RAM pressure). So the deploy uses **Azure OpenAI** for both.

This groundwork is **already done**: [`app/llm.py`](../apps/api/app/llm.py) and
[`app/embeddings.py`](../apps/api/app/embeddings.py) provide `AzureOpenAILLM` and an Azure
embedder, selected by `LLM_BACKEND=azure` / `EMBEDDING_BACKEND=azure`; the local
`torch`/`transformers`/`sentence-transformers` stack is an optional `[local]` extra, so the
deploy image installs none of it and stays tiny. The deploy just **wires environment
variables** — no code change.

### Target architecture

```
                 ┌─────────────────────────────────────────┐
   Browser  ───► │  Azure Container App (comnota-api)        │
                 │   • FastAPI                                │
                 │   • serves the built React app (static)   │ ──► Azure OpenAI
                 │   • SQLite (ephemeral) or Azure Postgres   │     (chat completions)
                 └─────────────────────────────────────────┘
```

- **Compute:** Azure Container Apps (scale-to-zero keeps it cheap; can use App Service
  for Containers instead).
- **Inference:** Azure OpenAI resource + a model deployment.
- **Frontend:** built to static files by `bun run build` and served by the API (single
  container, single URL), or split to Azure Static Web Apps later.
- **Data:** SQLite on the container is ephemeral (fine for a demo). Swap to Azure
  Database for PostgreSQL if persistence across restarts matters.

### Step plan (to be made precise during the live deploy)

- **A. Configure the backends (already coded).** Set `LLM_BACKEND=azure`,
  `EMBEDDING_BACKEND=azure`, and the `AZURE_OPENAI_*` env vars (endpoint, key, API version,
  chat + embedding deployment names). No code change — `FAKE_LLM` and the local backends
  still work for dev.
- **B. Provision Azure resources.** `az login`, then create: resource group → Azure
  OpenAI resource + model deployment → Azure Container Registry → Container Apps
  environment.
- **C. Containerize.** Write a `Dockerfile` for the API that also bundles the built web
  static (`bun run build`) and sets `WEB_DIST_DIR` so the API serves it at `/`. Slim
  install (no `local` extra) → no `torch` → small image.
- **D. Build, push, deploy.** Build the image, push to ACR, create the Container App,
  wire env vars and secrets (OpenAI key, endpoint, deployment name).
- **E. Verify live.** Hit the public URL: health check, create a note, ask a question,
  get a real answer from Azure OpenAI. Note cost, secrets handling, and persistence
  decisions.

*(This section will be rewritten with exact, tested commands after we run the deploy
together.)*

---

## Appendix

### Handy commands

| Command | Does |
|---|---|
| `make dev` | Run API (:8000) + web (:5173) |
| `make api` / `make web` | Run one side only |
| `make check` | Lint + format-check + typecheck (no tests) |
| `make test` | Backend tests (pytest, `FAKE_LLM` forced) |
| `make clean` | Wipe venv, node_modules, dist, SQLite db |
| `gh issue create` / `gh issue view N` | Create / read an issue |
| `gh pr create --fill` / `gh pr view --web` | Open / view a PR |
| `git switch -c <branch>` | Create and switch to a branch |

### Environment variables

| Variable | Default | Effect |
|---|---|---|
| `FAKE_LLM` | `0` | `1` → deterministic stub, no model loaded |
| `SKIP_MODEL_DOWNLOAD` | `0` | `1` → skip the warm-up download during `make setup` |
| `LLM_MODEL_ID` | `Qwen/Qwen2.5-1.5B-Instruct` | Override the local chat model |
| `EMBEDDING_MODEL_ID` | `paraphrase-multilingual-MiniLM-L12-v2` | Override the embedding model |
| `PORT` | `8000` | API port |

### More docs

- Root overview & troubleshooting: [`../README.md`](../README.md)
- Backend details, API surface, curl examples: [`../apps/api/README.md`](../apps/api/README.md)
