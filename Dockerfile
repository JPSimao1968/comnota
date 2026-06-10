# ============================================================
# Stage 1 — build the React frontend
# ============================================================
FROM oven/bun:1 AS web

WORKDIR /build/apps/web

# Install deps first (cache layer)
COPY apps/web/package.json apps/web/bun.lock ./
RUN bun install --frozen-lockfile

# Build the app
COPY apps/web/ ./
RUN bun run build
# Output lands at /build/apps/web/dist

# ============================================================
# Stage 2 — Python API (slim, no torch)
# ============================================================
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS api

WORKDIR /app/apps/api

# ---- Install Python deps (core only, no extras) ----
# Copy lockfiles first so this layer is cached independently of app code.
COPY apps/api/pyproject.toml apps/api/uv.lock ./

# Sync deps only (no project itself yet) — excludes optional extras.
RUN uv sync --frozen --no-install-project

# ---- Copy application source ----
COPY apps/api/ ./

# Final sync installs the project package into the already-resolved venv.
RUN uv sync --frozen

# ---- Copy built frontend ----
COPY --from=web /build/apps/web/dist /app/web/dist

# ---- Runtime config ----
ENV WEB_DIST_DIR=/app/web/dist
# Put the venv's bin on PATH so `python` / `uvicorn` resolve without the uv wrapper.
ENV PATH="/app/apps/api/.venv/bin:$PATH"

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
