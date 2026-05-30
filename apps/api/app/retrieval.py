"""BM25-based retrieval over all note chunks."""
from __future__ import annotations

from rank_bm25 import BM25Okapi

from app import db
from app.chunker import split_into_chunks


def _tokenize(text: str) -> list[str]:
    return text.lower().split()


def retrieve(query: str, k: int = 3) -> list[tuple[int, str, float]]:
    """Return top-k (note_id, chunk, score) tuples for query.

    Builds a BM25 index over all chunks from all notes at call time.
    Returns an empty list if there are no notes.
    """
    with db.get_connection() as conn:
        rows = conn.execute("SELECT id, body FROM notes").fetchall()

    if not rows:
        return []

    index_entries: list[tuple[int, str]] = []  # (note_id, chunk)
    for row in rows:
        for chunk in split_into_chunks(row["body"]):
            index_entries.append((row["id"], chunk))

    if not index_entries:
        return []

    corpus = [_tokenize(chunk) for _, chunk in index_entries]
    bm25 = BM25Okapi(corpus)
    scores = bm25.get_scores(_tokenize(query))

    ranked = sorted(
        zip(scores, index_entries),
        key=lambda x: x[0],
        reverse=True,
    )

    results: list[tuple[int, str, float]] = []
    for score, (note_id, chunk) in ranked[:k]:
        results.append((note_id, chunk, float(score)))
    return results
