"""Embedder abstraction: FakeEmbedder, AzureEmbedder, LocalEmbedder.

Backend selected via EMBEDDING_BACKEND env var:
  fake   → FakeEmbedder  (torch-free, deterministic)
  azure  → AzureEmbedder (openai SDK, lazy AzureOpenAI import)
  (default) → LocalEmbedder (sentence-transformers, lazy import)

All embedders implement:
    embed(texts: list[str]) -> list[list[float]]
"""

from __future__ import annotations

import hashlib
import math
import os

DEFAULT_EMBEDDING_MODEL_ID = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

# Module-level singleton for the chosen embedder.
_embedder_instance: FakeEmbedder | AzureEmbedder | LocalEmbedder | None = None

# Dimensionality used by FakeEmbedder — small enough to be fast in tests.
_FAKE_DIM = 64


class FakeEmbedder:
    """Deterministic, torch-free embedder derived from text hashes.

    Properties:
    - Same text always produces the same vector (deterministic).
    - Duplicated or near-identical text produces higher cosine similarity
      than unrelated text (due to shared n-gram hash buckets).
    - No external dependencies.
    """

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Return a list of float vectors, one per input text."""
        return [self._text_to_vector(t) for t in texts]

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _text_to_vector(self, text: str) -> list[float]:
        """Build a bag-of-character-ngrams vector using SHA-256 bucketing."""
        vec = [0.0] * _FAKE_DIM
        # Use character 3-grams so similar texts share many buckets.
        padded = text.lower()
        for i in range(len(padded) - 2):
            ngram = padded[i : i + 3]
            digest = hashlib.sha256(ngram.encode()).digest()
            bucket = digest[0] % _FAKE_DIM
            vec[bucket] += 1.0
        # Also add individual words so single-word queries still match.
        for word in padded.split():
            digest = hashlib.sha256(word.encode()).digest()
            bucket = digest[0] % _FAKE_DIM
            vec[bucket] += 2.0
        # L2-normalise so cosine == dot product.
        norm = math.sqrt(sum(x * x for x in vec))
        if norm > 0:
            vec = [x / norm for x in vec]
        return vec


class AzureEmbedder:
    """Embeddings via Azure OpenAI (openai SDK).

    Configuration (all required unless *client* is injected):
      AZURE_OPENAI_ENDPOINT              — resource endpoint
      AZURE_OPENAI_API_KEY               — Azure API key
      AZURE_OPENAI_API_VERSION           — defaults to "2024-10-21"
      AZURE_OPENAI_EMBEDDING_DEPLOYMENT  — deployment name

    Pass *client* for unit tests to avoid real network calls.
    """

    def __init__(self, client=None) -> None:
        deployment = os.environ.get("AZURE_OPENAI_EMBEDDING_DEPLOYMENT", "")
        if not deployment:
            raise ValueError(
                "AZURE_OPENAI_EMBEDDING_DEPLOYMENT env var is required for AzureEmbedder"
            )
        self._deployment = deployment

        if client is not None:
            self._client = client
        else:
            endpoint = os.environ.get("AZURE_OPENAI_ENDPOINT", "")
            api_key = os.environ.get("AZURE_OPENAI_API_KEY", "")
            if not endpoint or not api_key:
                raise ValueError(
                    "AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_API_KEY are required "
                    "when no client is injected into AzureEmbedder"
                )
            api_version = os.environ.get("AZURE_OPENAI_API_VERSION", "2024-10-21")
            from openai import AzureOpenAI  # noqa: PLC0415

            self._client = AzureOpenAI(
                azure_endpoint=endpoint,
                api_key=api_key,
                api_version=api_version,
            )

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Return embeddings from the Azure OpenAI embeddings endpoint."""
        resp = self._client.embeddings.create(model=self._deployment, input=texts)
        return [d.embedding for d in resp.data]


class LocalEmbedder:
    """Embedder backed by a local SentenceTransformer model.

    Heavy imports (sentence_transformers, torch) are deferred to the
    constructor so that merely importing this module stays torch-free.

    Model controlled via EMBEDDING_MODEL_ID env var.
    """

    def __init__(self) -> None:
        from sentence_transformers import SentenceTransformer  # noqa: PLC0415

        model_id = os.environ.get("EMBEDDING_MODEL_ID", DEFAULT_EMBEDDING_MODEL_ID)
        self._model = SentenceTransformer(model_id)

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Encode texts; returns list of plain Python float lists."""
        embeddings = self._model.encode(texts, convert_to_numpy=True)
        return [list(map(float, row)) for row in embeddings]


def get_embedder() -> FakeEmbedder | AzureEmbedder | LocalEmbedder:
    """Return the configured embedder singleton.

    Priority:
      EMBEDDING_BACKEND=fake  → FakeEmbedder
      EMBEDDING_BACKEND=azure → AzureEmbedder
      (default)               → LocalEmbedder
    """
    global _embedder_instance

    backend = os.environ.get("EMBEDDING_BACKEND", "")

    if backend == "fake":
        # FakeEmbedder is stateless — a fresh instance is fine.
        return FakeEmbedder()

    if backend == "azure":
        if not isinstance(_embedder_instance, AzureEmbedder):
            _embedder_instance = AzureEmbedder()
        return _embedder_instance

    # Default: local SentenceTransformer
    if not isinstance(_embedder_instance, LocalEmbedder):
        _embedder_instance = LocalEmbedder()
    return _embedder_instance
