"""Embedding-based retrieval over all note chunks.

Cosine similarity is computed in pure Python (no numpy / torch) so this
module is importable with the slim install (no local extra).

The embedder is selected via get_embedder() from app.embeddings.
"""

from __future__ import annotations

import math

from app.chunker import split_into_chunks
from app.embeddings import get_embedder
from app.notes import list_notes


def _cosine(a: list[float], b: list[float]) -> float:
    """Pure-Python cosine similarity between two equal-length vectors."""
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(x * x for x in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def retrieve(query: str, k: int = 3) -> list[tuple[int, str, float]]:
    """Return top-k (note_id, chunk, score) tuples for query.

    Encodes all note chunks and the query using the configured embedder,
    computes cosine similarity in pure Python, and returns results sorted
    descending by score.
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

    embedder = get_embedder()
    chunks = [chunk for _, chunk in index_entries]

    # Encode chunks + query in a single call where possible.
    all_texts = chunks + [query]
    all_embeddings = embedder.embed(all_texts)

    chunk_embeddings = all_embeddings[:-1]
    query_embedding = all_embeddings[-1]

    scored = [
        (_cosine(query_embedding, chunk_emb), note_id, chunk)
        for (note_id, chunk), chunk_emb in zip(index_entries, chunk_embeddings, strict=True)
    ]
    scored.sort(key=lambda x: x[0], reverse=True)

    results: list[tuple[int, str, float]] = []
    for score, note_id, chunk in scored[:k]:
        results.append((note_id, chunk, float(score)))
    return results
