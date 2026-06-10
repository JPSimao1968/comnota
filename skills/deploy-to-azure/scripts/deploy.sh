#!/usr/bin/env bash
#
# One-shot deploy of comnota to Azure Container Apps + Azure OpenAI.
# Run from the repo root, after: `az login`, `docker buildx version`, and the app being
# Azure-ready (see ../SKILL.md "Prerequisites"). Prints the live HTTPS URL at the end.
#
# The flow and the workarounds (model version, GlobalStandard quota, buildx instead of
# ACR Tasks, amd64 cross-build, fresh-revision rollout) are explained in ../SKILL.md.
set -euo pipefail

# ---- Parameters (override via env) ------------------------------------------------------
LOC="${LOC:-swedencentral}"
RG="${RG:-rg-comnota}"
AOAI="${AOAI:-aoai-comnota}"
ACR="${ACR:-acrcomnota}"
LAW="${LAW:-law-comnota}"
ENV_NAME="${ENV_NAME:-cae-comnota}"
APP="${APP:-comnota}"
CHAT_DEPLOYMENT="${CHAT_DEPLOYMENT:-gpt-4.1-mini}"
CHAT_MODEL="${CHAT_MODEL:-gpt-4.1-mini}"
CHAT_VERSION="${CHAT_VERSION:-2025-04-14}"
EMBED_DEPLOYMENT="${EMBED_DEPLOYMENT:-text-embedding-3-small}"
EMBED_VERSION="${EMBED_VERSION:-1}"
MODEL_SKU="${MODEL_SKU:-GlobalStandard}"   # GlobalStandard usually has quota on fresh subs
IMAGE_TAG="${IMAGE_TAG:-v1}"
API_VERSION="${API_VERSION:-2024-10-21}"

say() { printf '\n\033[36m=== %s ===\033[0m\n' "$1"; }

# ---- Phase 1: provision -----------------------------------------------------------------
say "Registering resource providers"
for p in Microsoft.App Microsoft.ContainerRegistry Microsoft.CognitiveServices Microsoft.OperationalInsights; do
  az provider register -n "$p" >/dev/null
done
for i in $(seq 1 60); do
  pending=0
  for p in Microsoft.App Microsoft.ContainerRegistry Microsoft.CognitiveServices Microsoft.OperationalInsights; do
    [ "$(az provider show -n "$p" --query registrationState -o tsv)" = "Registered" ] || pending=1
  done
  [ "$pending" -eq 0 ] && { echo "all providers registered"; break; }
  [ "$i" -eq 60 ] && { echo "ERROR: providers still registering after 600s"; exit 1; }
  sleep 10
done

say "Resource group $RG ($LOC)"
az group create -n "$RG" -l "$LOC" -o none

say "Azure OpenAI account $AOAI"
az cognitiveservices account create -n "$AOAI" -g "$RG" -l "$LOC" \
  --kind OpenAI --sku S0 --custom-domain "$AOAI" -o none

say "Deploying models ($MODEL_SKU): $CHAT_MODEL:$CHAT_VERSION + text-embedding-3-small:$EMBED_VERSION"
echo "(if this fails with ServiceModelDeprecated or InsufficientQuota, run:"
echo "   az cognitiveservices account list-models -g $RG -n $AOAI -o table"
echo "   az cognitiveservices usage list -l $LOC --query \"[?limit>\\\`0\\\`]\" -o table"
echo " and pick a current model/version with quota — see ../SKILL.md gotchas 1 & 2)"
az cognitiveservices account deployment create -g "$RG" -n "$AOAI" \
  --deployment-name "$CHAT_DEPLOYMENT" --model-name "$CHAT_MODEL" --model-version "$CHAT_VERSION" \
  --model-format OpenAI --sku-name "$MODEL_SKU" --sku-capacity 10 -o none
az cognitiveservices account deployment create -g "$RG" -n "$AOAI" \
  --deployment-name "$EMBED_DEPLOYMENT" --model-name text-embedding-3-small --model-version "$EMBED_VERSION" \
  --model-format OpenAI --sku-name "$MODEL_SKU" --sku-capacity 10 -o none

AOAI_ENDPOINT=$(az cognitiveservices account show -g "$RG" -n "$AOAI" --query properties.endpoint -o tsv)
AOAI_KEY=$(az cognitiveservices account keys list -g "$RG" -n "$AOAI" --query key1 -o tsv)

say "Container registry $ACR (Basic)"
az acr create -n "$ACR" -g "$RG" --sku Basic -o none

say "Container Apps extension + Log Analytics + environment"
az extension add --upgrade -n containerapp -o none 2>/dev/null || true
az monitor log-analytics workspace create -g "$RG" -n "$LAW" -l "$LOC" -o none
WSID=$(az monitor log-analytics workspace show -g "$RG" -n "$LAW" --query customerId -o tsv)
WSKEY=$(az monitor log-analytics workspace get-shared-keys -g "$RG" -n "$LAW" --query primarySharedKey -o tsv)
az containerapp env create -n "$ENV_NAME" -g "$RG" -l "$LOC" \
  --logs-workspace-id "$WSID" --logs-workspace-key "$WSKEY" -o none

# ---- Phase 2: build & deploy ------------------------------------------------------------
say "Building amd64 image and pushing to $ACR (buildx, not ACR Tasks)"
az acr login -n "$ACR"
docker buildx create --name comnotabuilder --driver docker-container --use 2>/dev/null || \
  docker buildx use comnotabuilder
docker buildx build --builder comnotabuilder --platform linux/amd64 \
  -t "$ACR.azurecr.io/$APP:$IMAGE_TAG" --push .

say "Creating Container App $APP (external ingress, single replica)"
az acr update -n "$ACR" --admin-enabled true -o none
ACR_USER=$(az acr credential show -n "$ACR" --query username -o tsv)
ACR_PASS=$(az acr credential show -n "$ACR" --query "passwords[0].value" -o tsv)
FQDN=$(az containerapp create -n "$APP" -g "$RG" --environment "$ENV_NAME" \
  --image "$ACR.azurecr.io/$APP:$IMAGE_TAG" \
  --registry-server "$ACR.azurecr.io" --registry-username "$ACR_USER" --registry-password "$ACR_PASS" \
  --target-port 8000 --ingress external \
  --min-replicas 1 --max-replicas 1 --cpu 0.5 --memory 1.0Gi \
  --secrets aoai-key="$AOAI_KEY" \
  --env-vars LLM_BACKEND=azure EMBEDDING_BACKEND=azure \
    AZURE_OPENAI_ENDPOINT="$AOAI_ENDPOINT" \
    AZURE_OPENAI_CHAT_DEPLOYMENT="$CHAT_DEPLOYMENT" \
    AZURE_OPENAI_EMBEDDING_DEPLOYMENT="$EMBED_DEPLOYMENT" \
    AZURE_OPENAI_API_VERSION="$API_VERSION" \
    "AZURE_OPENAI_API_KEY=secretref:aoai-key" \
  --query properties.configuration.ingress.fqdn -o tsv)

say "Deployed"
echo "Live URL: https://$FQDN/"
echo "Verify:   curl -s https://$FQDN/healthz"
