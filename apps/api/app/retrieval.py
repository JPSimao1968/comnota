"""Sentence-transformer embedding-based retrieval over all note chunks."""
from __future__ import annotations

import os
from typing import Optional

from sentence_transformers import SentenceTransformer
from sentence_transformers import util as st_util

from app.notes import list_notes
from app.chunker import split_into_chunks

DEFAULT_EMBEDDING_MODEL_ID = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

# Module-level singleton — loaded at most once per process.
_embedder: Optional[SentenceTransformer] = None


def _get_embedder() -> SentenceTransformer:
    """Return the cached SentenceTransformer singleton, loading it on first call."""
    global _embedder
    if _embedder is None:
        model_id = os.environ.get("EMBEDDING_MODEL_ID", DEFAULT_EMBEDDING_MODEL_ID)
        _embedder = SentenceTransformer(model_id)
    return _embedder


def retrieve(query: str, k: int = 3) -> list[tuple[int, str, float]]:
    """Return top-k (note_id, chunk, score) tuples for query.

    Encodes all note chunks and the query using a sentence-transformer model,
    computes cosine similarity, and returns results sorted descending by score.
    Returns an empty list if there are no notes or no chunks.
    """
    notes = list_notes()

    if not notes:
        return []

    index_entries: list[tuple[int, str]] = []  # (note_id, chunk)
    for note in notes:
        text = f"{note['title']}\n\n{note['body']}"
        for chunk in split_into_chunks(text):
            index_entries.append((note["id"], chunk))

    if not index_entries:
        return []

    embedder = _get_embedder()
    chunks = [chunk for _, chunk in index_entries]

    chunk_embeddings = embedder.encode(chunks, convert_to_tensor=True)
    query_embedding = embedder.encode(query, convert_to_tensor=True)

    scores = st_util.cos_sim(query_embedding, chunk_embeddings)[0]

    ranked = sorted(
        zip(scores.tolist(), index_entries),
        key=lambda x: x[0],
        reverse=True,
    )

    results: list[tuple[int, str, float]] = []
    for score, (note_id, chunk) in ranked[:k]:
        results.append((note_id, chunk, float(score)))
    return results
