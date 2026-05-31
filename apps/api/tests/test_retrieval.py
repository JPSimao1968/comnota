"""Tests for sentence-transformer-based retrieval.

Contract assertions covered:
  #2  — rank_bm25 is gone; sentence-transformers is present in source
  #3  — retrieve() signature and return shape unchanged
  #6  — _get_embedder() is a singleton

All tests run with FAKE_LLM=1 (via conftest) and mock the embedder to avoid
any HuggingFace model download during the test suite.
"""

from __future__ import annotations

import pytest

from app import db

# ---------------------------------------------------------------------------
# Shared fixture: patch _embedder so no download happens
# ---------------------------------------------------------------------------


class _FakeEmbedder:
    """Minimal stand-in for SentenceTransformer.

    encode() returns a simple bag-of-words overlap vector so that retrieval
    tests can assert shape / sorting without loading real weights.
    """

    VOCAB = ["porto", "lisbon", "age", "years", "name", "ricardo", "content", "number", "text"]

    def encode(self, texts, convert_to_tensor=False):
        import torch

        if isinstance(texts, str):
            texts = [texts]

        def _vec(t: str):
            t_lower = t.lower()
            return [float(w in t_lower) for w in self.VOCAB]

        matrix = [_vec(t) for t in texts]
        tensor = torch.tensor(matrix)
        if (
            len(tensor.shape) == 2
            and tensor.shape[0] == 1
            and isinstance(texts, list)
            and len(texts) == 1
        ):
            # single query: return 1-D tensor to match SentenceTransformer behaviour
            return tensor[0]
        return tensor


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    """Give each test its own in-memory (tmp) SQLite database."""
    db_path = str(tmp_path / "test.db")
    monkeypatch.setattr(db, "DB_PATH", db_path)
    db.init_db()
    yield


@pytest.fixture(autouse=True)
def patch_embedder(monkeypatch):
    """Replace the singleton embedder with a FakeEmbedder for all tests.

    This prevents any HuggingFace download during `make test`.
    """
    import app.retrieval as ret_module

    fake = _FakeEmbedder()
    # Reset the singleton so each test starts clean, then inject the fake.
    monkeypatch.setattr(ret_module, "_embedder", fake)
    yield fake


# ---------------------------------------------------------------------------
# Contract #2 — no rank_bm25, sentence-transformers referenced in source
# ---------------------------------------------------------------------------


def test_retrieval_does_not_import_rank_bm25():
    """retrieval module must not import rank_bm25."""
    import inspect

    import app.retrieval as ret_module

    source = inspect.getsource(ret_module)
    assert "rank_bm25" not in source, "app/retrieval.py still references rank_bm25"


def test_retrieval_imports_sentence_transformers():
    """retrieval module must reference sentence_transformers."""
    import inspect

    import app.retrieval as ret_module

    source = inspect.getsource(ret_module)
    assert "sentence_transformers" in source, (
        "app/retrieval.py does not reference sentence_transformers"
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


# ---------------------------------------------------------------------------
# Contract #6 — singleton embedder
# ---------------------------------------------------------------------------


def test_get_embedder_is_singleton():
    """Two consecutive _get_embedder() calls return the same object (id equality).

    The patch_embedder fixture sets _embedder to a FakeEmbedder instance.
    _get_embedder() must return the already-set singleton without creating a new one.
    """
    from app.retrieval import _get_embedder

    first = _get_embedder()
    second = _get_embedder()
    assert first is second, "_get_embedder() must return the same cached singleton"
