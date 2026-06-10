"""Tests for embedding-based retrieval.

Contract assertions covered:
  #2  — rank_bm25 is gone; retrieval uses embedder (not direct sentence-transformers)
  #3  — retrieve() signature and return shape unchanged

All tests run with FAKE_LLM=1 + EMBEDDING_BACKEND=fake (via conftest) so
no torch / sentence-transformers download is needed.
"""

from __future__ import annotations

import pytest

from app import db

# ---------------------------------------------------------------------------
# Shared fixture: isolated DB per test
# ---------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    """Give each test its own in-memory (tmp) SQLite database."""
    db_path = str(tmp_path / "test.db")
    monkeypatch.setattr(db, "DB_PATH", db_path)
    db.init_db()
    yield


# ---------------------------------------------------------------------------
# Contract #2 — no rank_bm25; retrieval no longer has direct ST import at top level
# ---------------------------------------------------------------------------


def test_retrieval_does_not_import_rank_bm25():
    """retrieval module must not import rank_bm25."""
    import inspect

    import app.retrieval as ret_module

    source = inspect.getsource(ret_module)
    assert "rank_bm25" not in source, "app/retrieval.py still references rank_bm25"


def test_retrieval_uses_get_embedder():
    """retrieval module must use get_embedder() from app.embeddings."""
    import inspect

    import app.retrieval as ret_module

    source = inspect.getsource(ret_module)
    assert "get_embedder" in source, (
        "app/retrieval.py does not use get_embedder from app.embeddings"
    )


# ---------------------------------------------------------------------------
# Contract #3 — signature and return shape
# ---------------------------------------------------------------------------


def test_retrieve_returns_empty_list_when_no_notes():
    """retrieve() returns [] when DB has no notes."""
    from app.retrieval import retrieve

    result = retrieve("anything")
    assert result == []


def test_retrieve_returns_list_of_tuples():
    """retrieve() returns list of (int, str, float) tuples."""
    from app.notes import create_note
    from app.retrieval import retrieve

    create_note("location", "I'm from Porto")
    create_note("age", "I'm 35 years old")

    results = retrieve("Where is Ricardo from", k=2)

    assert isinstance(results, list)
    assert len(results) <= 2
    for item in results:
        assert isinstance(item, tuple)
        assert len(item) == 3
        note_id, chunk, score = item
        assert isinstance(note_id, int)
        assert isinstance(chunk, str)
        assert isinstance(score, float)


def test_retrieve_sorted_descending():
    """retrieve() results must be sorted descending by score."""
    from app.notes import create_note
    from app.retrieval import retrieve

    create_note("location", "I'm from Porto")
    create_note("age", "I'm 35 years old")
    create_note("name", "my name is Ricardo")

    results = retrieve("Where is Ricardo from", k=3)
    scores = [score for _, _, score in results]
    assert scores == sorted(scores, reverse=True), "Results are not sorted descending by score"


def test_retrieve_respects_k_limit():
    """retrieve() returns at most k results."""
    from app.notes import create_note
    from app.retrieval import retrieve

    for i in range(5):
        create_note(f"note{i}", f"Content number {i} with some text")

    results = retrieve("content text", k=2)
    assert len(results) <= 2


def test_retrieve_k_1_returns_at_most_one():
    """retrieve(k=1) returns at most 1 result."""
    from app.notes import create_note
    from app.retrieval import retrieve

    create_note("a", "Alpha text here")
    create_note("b", "Beta text here")

    results = retrieve("text", k=1)
    assert len(results) <= 1
