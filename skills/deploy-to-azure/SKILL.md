---
name: deploy-to-azure
description: >-
  Deploy the comnota app (FastAPI + built React + Azure OpenAI backends) to Azure
  Container Apps as a single public container, end to end, the way it was done the first
  time. Use this WHENEVER the user wants to ship, deploy, publish, or "put comnota on
  Azure" — including phrasings like "deploy to azure", "get this live", "make a public
  URL", "azure container apps", "deploy the app", or "ship it" — even if they don't name
  Azure explicitly. It covers provisioning Azure OpenAI + a registry + a Container Apps
  environment, building an amd64 image, deploying it with the right env wiring, and
  verifying the live URL. It also encodes the five failure modes that bite first-timers
  (model deprecation, zero regional quota, blocked ACR cloud builds, arm64→amd64, and
  stale revisions) so the deploy lands in one pass instead of three.
---

# Deploy comnota to Azure

This skill deploys **comnota** — a FastAPI backend that serves the built React frontend
and talks to **Azure OpenAI** for chat + embeddings — to **Azure Container Apps** as a
single public container with an HTTPS URL.

The end state: one Container App, external ingress, real `gpt-4.1-mini` answers, reachable
from any browser. There is **no local ML** in the deployed image (torch lives in an
optional extra that the production image never installs), so the image is small (~300 MB)
and inference is a cheap API call.

You can run the bundled one-shot script (`scripts/deploy.sh`) or follow the steps below.
Either way, **read the "Five gotchas" section first** — they are why a naive deploy fails,
and handling them up front is the whole point of doing this in one pass.

## Prerequisites

1. **Azure CLI logged in**: `az account show` succeeds. One subscription is fine.
2. **Docker with buildx**: `docker buildx version` works. The build targets `linux/amd64`
   even on an Apple-Silicon (arm64) host — buildx cross-builds it.
3. **The app is already Azure-ready** (this is "Phase 0", done once in code). Confirm the
   backend has these seams — if any is missing, do this first or the deploy is pointless:
   - `app/llm.py` selects an `AzureOpenAILLM` when `LLM_BACKEND=azure`.
   - `AzureOpenAILLM.complete_stream` **skips stream chunks whose `choices` list is empty**.
     Azure sends an empty-`choices` first chunk (content-filter metadata); without the
     guard the streaming endpoint fails with "list index out of range". The UI uses the
     streaming endpoint, so this *will* surface in the browser even if `/api/chat` (the
     non-stream path) tests fine.
   - `app/embeddings.py` selects an Azure embedder when `EMBEDDING_BACKEND=azure`.
   - `app/main.py` serves the built frontend at `/` when `WEB_DIST_DIR` is set, and mounts
     the API under **both** `/` and `/api`.
   - `torch`/`transformers`/`sentence-transformers` are an optional `[local]` extra, NOT
     core deps; `openai` is core.
   - A `Dockerfile` exists at the repo root (multi-stage: bun builds web → python-slim runs
     the API + serves the static `dist`).
4. **`containerapp` CLI extension**: `az extension add --upgrade -n containerapp`.

## Parameters (defaults are what we used)

```bash
LOC=swedencentral          # region: has gpt-4.1-mini + text-embedding-3-small
RG=rg-comnota
AOAI=aoai-comnota          # Azure OpenAI resource (custom-domain → globally unique)
ACR=acrcomnota             # registry (globally unique, lowercase alphanumeric)
LAW=law-comnota            # Log Analytics workspace
ENV=cae-comnota            # Container Apps environment
APP=comnota                # the Container App
CHAT_DEPLOYMENT=gpt-4.1-mini
EMBED_DEPLOYMENT=text-embedding-3-small
IMAGE_TAG=v1
```

If `$AOAI` or `$ACR` collide with an existing global name, add a short suffix.

---

## Five gotchas (read before deploying)

These are the failures that turn a one-pass deploy into a three-pass slog. Each step below
already accounts for them; this is the *why*.

1. **Model versions get deprecated.** The "obvious" `gpt-4o-mini:2024-07-18` is deprecated
   and the API refuses to deploy it, even though it still appears in the catalog. Before
   deploying a model, list what's actually deployable and current:
   `az cognitiveservices account list-models -g $RG -n $AOAI -o table`. We use
   `gpt-4.1-mini:2025-04-14`.
2. **Regional Standard quota is often 0 on a fresh subscription.** Deploying `gpt-4.1-mini`
   as `Standard` fails with `InsufficientQuota` (limit 0). The `GlobalStandard` SKU usually
   has quota (we saw 200K TPM). Check with
   `az cognitiveservices usage list -l $LOC --query "[?limit>\`0\`]" -o table` and deploy as
   **GlobalStandard**. (Trade-off: GlobalStandard routes globally, not region-pinned.)
3. **Cloud `az acr build` may be blocked.** On some subscriptions it returns
   `TasksOperationsNotAllowed`. Don't fight it — build locally with
   `docker buildx --platform linux/amd64 ... --push` straight to the registry.
4. **Host arch ≠ Azure arch.** Apple Silicon is arm64; Azure runs amd64. Always build with
   `--platform linux/amd64` (buildx + QEMU handle the cross-build). A docker-container
   buildx driver is required for cross-arch `--push`.
5. **Updating the image doesn't always roll the replica.** `az containerapp update --image`
   with no new revision suffix can leave the **stale replica running** (control plane shows
   the new image, data plane still runs the old one — tell-tale: ephemeral DB state and old
   behavior survive). **Always pass `--revision-suffix <new>`** on every image change to
   force a fresh revision, and verify the rollout behaviorally.

---

## Phase 1 — Provision

```bash
# 1. Register providers (async; wait until all say Registered)
for p in Microsoft.App Microsoft.ContainerRegistry Microsoft.CognitiveServices Microsoft.OperationalInsights; do
  az provider register -n "$p"
done
# poll: az provider show -n Microsoft.App --query registrationState -o tsv  → "Registered"

# 2. Resource group
az group create -n "$RG" -l "$LOC"

# 3. Azure OpenAI resource (custom-domain is required for a usable endpoint)
az cognitiveservices account create -n "$AOAI" -g "$RG" -l "$LOC" \
  --kind OpenAI --sku S0 --custom-domain "$AOAI"

# 4. Deploy the two models — GlobalStandard (see gotchas 1 & 2). Verify versions/quota first.
az cognitiveservices account deployment create -g "$RG" -n "$AOAI" \
  --deployment-name "$CHAT_DEPLOYMENT" --model-name gpt-4.1-mini --model-version 2025-04-14 \
  --model-format OpenAI --sku-name GlobalStandard --sku-capacity 10
az cognitiveservices account deployment create -g "$RG" -n "$AOAI" \
  --deployment-name "$EMBED_DEPLOYMENT" --model-name text-embedding-3-small --model-version 1 \
  --model-format OpenAI --sku-name GlobalStandard --sku-capacity 10

# 5. Capture endpoint + key (key stays out of logs)
AOAI_ENDPOINT=$(az cognitiveservices account show -g "$RG" -n "$AOAI" --query properties.endpoint -o tsv)
AOAI_KEY=$(az cognitiveservices account keys list -g "$RG" -n "$AOAI" --query key1 -o tsv)

# 6. Container registry
az acr create -n "$ACR" -g "$RG" --sku Basic

# 7. Log Analytics workspace (the Container Apps env needs it)
az monitor log-analytics workspace create -g "$RG" -n "$LAW" -l "$LOC"
WSID=$(az monitor log-analytics workspace show -g "$RG" -n "$LAW" --query customerId -o tsv)
WSKEY=$(az monitor log-analytics workspace get-shared-keys -g "$RG" -n "$LAW" --query primarySharedKey -o tsv)

# 8. Container Apps environment
az containerapp env create -n "$ENV" -g "$RG" -l "$LOC" \
  --logs-workspace-id "$WSID" --logs-workspace-key "$WSKEY"
```

## Phase 2 — Build & deploy

```bash
# 1. Auth docker to the registry
az acr login -n "$ACR"

# 2. Cross-build amd64 and push straight to ACR (skip `az acr build`; see gotchas 3 & 4)
docker buildx create --name comnotabuilder --driver docker-container --use 2>/dev/null || \
  docker buildx use comnotabuilder
docker buildx build --builder comnotabuilder --platform linux/amd64 \
  -t "$ACR.azurecr.io/$APP:$IMAGE_TAG" --push .

# 3. Registry pull creds for the Container App (admin user is simplest for a demo;
#    managed identity is the hardening step)
az acr update -n "$ACR" --admin-enabled true
ACR_USER=$(az acr credential show -n "$ACR" --query username -o tsv)
ACR_PASS=$(az acr credential show -n "$ACR" --query "passwords[0].value" -o tsv)

# 4. Create the Container App — external ingress, single replica (SQLite can't span
#    replicas), key as a secret, backends wired to Azure OpenAI.
az containerapp create -n "$APP" -g "$RG" --environment "$ENV" \
  --image "$ACR.azurecr.io/$APP:$IMAGE_TAG" \
  --registry-server "$ACR.azurecr.io" --registry-username "$ACR_USER" --registry-password "$ACR_PASS" \
  --target-port 8000 --ingress external \
  --min-replicas 1 --max-replicas 1 --cpu 0.5 --memory 1.0Gi \
  --secrets aoai-key="$AOAI_KEY" \
  --env-vars LLM_BACKEND=azure EMBEDDING_BACKEND=azure \
    AZURE_OPENAI_ENDPOINT="$AOAI_ENDPOINT" \
    AZURE_OPENAI_CHAT_DEPLOYMENT="$CHAT_DEPLOYMENT" \
    AZURE_OPENAI_EMBEDDING_DEPLOYMENT="$EMBED_DEPLOYMENT" \
    AZURE_OPENAI_API_VERSION=2024-10-21 \
    "AZURE_OPENAI_API_KEY=secretref:aoai-key" \
  --query properties.configuration.ingress.fqdn -o tsv
```

The last command prints the FQDN. The app is at `https://<FQDN>/`.

### Redeploying a new image (do it right — gotcha 5)

```bash
docker buildx build --builder comnotabuilder --platform linux/amd64 \
  -t "$ACR.azurecr.io/$APP:v2" --push .
az containerapp update -n "$APP" -g "$RG" \
  --image "$ACR.azurecr.io/$APP:v2" --revision-suffix v2   # NEW suffix → fresh replica
```

Then verify behaviorally (below), don't trust the control plane alone.

## Phase 3 — Verify (live)

```bash
URL="https://$(az containerapp show -n "$APP" -g "$RG" --query properties.configuration.ingress.fqdn -o tsv)"
curl -s --retry 25 --retry-delay 3 --retry-connrefused --retry-all-errors "$URL/healthz"   # {"status":"ok"}
curl -s "$URL/" | head -c 80                                                                # <title>comnota</title>
curl -s -X POST "$URL/api/notes" -H "Content-Type: application/json" \
  -d '{"title":"Lisbon trip","body":"I visited Lisbon in May and loved the pastel de nata."}'
curl -s -X POST "$URL/api/chat" -H "Content-Type: application/json" \
  -d '{"question":"Where was my trip?"}'                                                    # real answer + context_note_ids
# The UI uses the streaming endpoint — exercise it too:
curl -sN -X POST "$URL/api/chat/stream" -H "Content-Type: application/json" \
  -d '{"question":"Where was my trip?"}'   # expect context → token… → done, NO error event
```

Always test `/api/chat/stream`, not just `/api/chat` — the UI streams, and the streaming
path has its own failure surface (e.g. Azure's first stream chunk has empty `choices`).

## After deploying — flag these to the user

- **Publicly open**: anyone with the URL can use it and spend OpenAI tokens. Lock down with
  ingress IP restrictions or auth if it should not be open.
- **Ephemeral SQLite**: notes reset on every replica restart/redeploy. For persistence,
  mount Azure Files or move to Azure Database for PostgreSQL.
- **Cost**: ACR Basic (~$5/mo) + pay-per-token OpenAI + Container Apps. To stop idle cost,
  set `--min-replicas 0` (accepts cold starts) or tear down.

## Teardown

```bash
az group delete -n "$RG" --yes --no-wait   # removes everything created here
```

## One-shot

`scripts/deploy.sh` runs Phases 1–2 end to end with the gotcha-workarounds baked in. Read
its parameter block, ensure prerequisites, then run it from the repo root. It prints the
live URL at the end. Use the steps above when you need to deviate or when something fails
and you need to understand which phase you're in.

The script is a **first deploy** — it creates resources and the Container App. To ship a
new image afterwards, don't re-run it; use the redeploy command above (rebuild with a new
tag, then `az containerapp update --image ... --revision-suffix <new>`). To start over,
tear down first (`az group delete -n "$RG"`).
