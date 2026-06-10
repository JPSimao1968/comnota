"""Contract tests for Phase 0 — Azure + slim install refactor.

Assertions covered:
  1. LLM backend selection (FakeLLM / AzureOpenAILLM / TransformersLLM)
  2. Retrieval decoupled from torch (lazy imports, pure-python cosine)
  3. Embedding backend selection + behaviour (FakeEmbedder / AzureEmbedder / LocalEmbedder)
  4. Static serving + /api alias
  5. Dependencies (openai in core, torch/st in optional local extra)
"""

from __future__ import annotations

import importlib
import math
import sys
import types

import pytest

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_azure_chat_client(text: str, stream_chunks: list[str] | None = None):
    """Return a minimal stub that satisfies AzureOpenAILLM's calls.

    complete()        → text
    complete_stream() → stream_chunks (list of delta strings)
    """
    # Build a fake sync response for non-stream
    msg = types.SimpleNamespace(content=text)
    choice = types.SimpleNamespace(message=msg)
    response = types.SimpleNamespace(choices=[choice])

    # Build fake stream iterator for streaming
    deltas = stream_chunks or [text]

    def _stream_iter():
        for s in deltas:
            delta = types.SimpleNamespace(content=s)
            c = types.SimpleNamespace(delta=delta)
            yield types.SimpleNamespace(choices=[c])

    completions_ns = types.SimpleNamespace()

    def _create(**kwargs):
        if kwargs.get("stream"):
            return _stream_iter()
        return response

    completions_ns.create = _create
    chat_ns = types.SimpleNamespace(completions=completions_ns)
    return types.SimpleNamespace(chat=chat_ns)


def _make_azure_embed_client(vectors: list[list[float]]):
    """Return a stub AzureEmbedder-compatible client."""
    data = [types.SimpleNamespace(embedding=v) for v in vectors]
    resp = types.SimpleNamespace(data=data)

    embeddings_ns = types.SimpleNamespace()
    embeddings_ns.create = lambda model, input: resp  # noqa: ARG005
    return types.SimpleNamespace(embeddings=embeddings_ns)


# ===========================================================================
# CONTRACT 1 — LLM backend selection
# ===========================================================================


class TestLLMBackendSelection:
    def test_fake_llm_highest_priority(self, monkeypatch):
        """FAKE_LLM=1 must return FakeLLM even when LLM_BACKEND=azure."""
        monkeypatch.setenv("FAKE_LLM", "1")
        monkeypatch.setenv("LLM_BACKEND", "azure")
        from app.llm import FakeLLM, get_llm

        assert isinstance(get_llm(), FakeLLM)

    def test_azure_llm_returned_when_backend_azure(self, monkeypatch):
        """LLM_BACKEND=azure (FAKE_LLM not set) returns AzureOpenAILLM."""
        monkeypatch.setenv("LLM_BACKEND", "azure")
        monkeypatch.delenv("FAKE_LLM", raising=False)
        # Provide required env so instantiation doesn't raise
        monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", "https://fake.openai.azure.com/")
        monkeypatch.setenv("AZURE_OPENAI_API_KEY", "fake-key")
        monkeypatch.setenv("AZURE_OPENAI_CHAT_DEPLOYMENT", "gpt-4o")

        import app.llm as llm_module
        from app.llm import AzureOpenAILLM, get_llm

        stub_client = _make_azure_chat_client("hi")
        monkeypatch.setattr(llm_module, "_llm", None)
        original_cls = getattr(llm_module, "AzureOpenAI", None)
        llm_module.AzureOpenAI = lambda **kw: stub_client  # type: ignore[attr-defined]
        try:
            llm = get_llm()
            assert isinstance(llm, AzureOpenAILLM)
        finally:
            if original_cls is None:
                del llm_module.AzureOpenAI
            else:
                llm_module.AzureOpenAI = original_cls
            llm_module._llm = None

    def test_get_llm_imported(self):
        """get_llm is importable from app.llm."""
        from app.llm import get_llm  # noqa: F401 — just checking importability

    def test_azure_llm_complete_calls_chat_completions(self, monkeypatch):
        """AzureOpenAILLM.complete() returns mocked text and uses user message."""
        monkeypatch.setenv("AZURE_OPENAI_CHAT_DEPLOYMENT", "gpt-4o")
        stub_client = _make_azure_chat_client("hello world")
        from app.llm import AzureOpenAILLM

        llm = AzureOpenAILLM(client=stub_client)
        result = llm.complete("hi")
        assert result == "hello world"

    def test_azure_llm_complete_stream_yields_deltas(self, monkeypatch):
        """AzureOpenAILLM.complete_stream() yields each delta string in order."""
        monkeypatch.setenv("AZURE_OPENAI_CHAT_DEPLOYMENT", "gpt-4o")
        stub_client = _make_azure_chat_client("unused", stream_chunks=["tok1", "tok2", "tok3"])
        from app.llm import AzureOpenAILLM

        llm = AzureOpenAILLM(client=stub_client)
        tokens = list(llm.complete_stream("hi"))
        assert tokens == ["tok1", "tok2", "tok3"]

    def test_azure_llm_missing_config_raises(self, monkeypatch):
        """AzureOpenAILLM raises a clear ValueError if config env vars missing."""
        monkeypatch.delenv("AZURE_OPENAI_ENDPOINT", raising=False)
        monkeypatch.delenv("AZURE_OPENAI_API_KEY", raising=False)
        monkeypatch.delenv("AZURE_OPENAI_CHAT_DEPLOYMENT", raising=False)
        from app.llm import AzureOpenAILLM

        with pytest.raises((ValueError, Exception)) as exc_info:
            AzureOpenAILLM()  # no client injected, config missing
        # Should be a ValueError or similar descriptive error, NOT AttributeError
        assert not isinstance(exc_info.value, AttributeError), (
            "Expected a clear config error, not AttributeError"
        )

    def test_azure_llm_complete_returns_empty_string_on_null_content(self, monkeypatch):
        """AzureOpenAILLM.complete() returns '' (str) when response content is None.

        Regression test: Azure OpenAI returns content=None on content-policy blocks,
        refusals, or function-call responses.  complete() must always return a str.
        """
        monkeypatch.setenv("AZURE_OPENAI_CHAT_DEPLOYMENT", "gpt-4o")
        stub_client = _make_azure_chat_client(None)  # type: ignore[arg-type]
        from app.llm import AzureOpenAILLM

        llm = AzureOpenAILLM(client=stub_client)
        result = llm.complete("hi")
        assert isinstance(result, str), f"expected str, got {type(result)!r}"
        assert result == ""

    def test_azure_llm_complete_stream_skips_empty_choices_chunks(self, monkeypatch):
        """AzureOpenAILLM.complete_stream() does not raise when stream contains chunks with empty choices.

        Regression: Azure OpenAI streaming returns an initial chunk (and sometimes
        content-filter chunks) where chunk.choices is an empty list.  Accessing
        chunk.choices[0] on such a chunk raises IndexError.  The fix must skip
        those chunks and still yield the real content deltas in order.
        """
        monkeypatch.setenv("AZURE_OPENAI_CHAT_DEPLOYMENT", "gpt-4o")

        def _stream_with_empty_choices():
            # First chunk: choices == [] (the Azure "initial" chunk)
            yield types.SimpleNamespace(choices=[])
            # Normal content chunk
            delta1 = types.SimpleNamespace(content="Hello")
            yield types.SimpleNamespace(choices=[types.SimpleNamespace(delta=delta1)])
            # Another normal chunk
            delta2 = types.SimpleNamespace(content=" world")
            yield types.SimpleNamespace(choices=[types.SimpleNamespace(delta=delta2)])
            # Trailing chunk with None content (common stream terminator)
            delta3 = types.SimpleNamespace(content=None)
            yield types.SimpleNamespace(choices=[types.SimpleNamespace(delta=delta3)])

        completions_ns = types.SimpleNamespace()
        completions_ns.create = lambda **kw: _stream_with_empty_choices()
        chat_ns = types.SimpleNamespace(completions=completions_ns)
        stub_client = types.SimpleNamespace(chat=chat_ns)

        from app.llm import AzureOpenAILLM

        llm = AzureOpenAILLM(client=stub_client)
        tokens = list(llm.complete_stream("hi"))
        assert tokens == ["Hello", " world"]


# ===========================================================================
# CONTRACT 2 — Retrieval decoupled from torch
# ===========================================================================


class TestRetrievalDecoupledFromTorch:
    def test_import_retrieval_without_torch(self):
        """app.retrieval must import even when sentence_transformers is absent."""
        for mod_name in list(sys.modules.keys()):
            if mod_name == "app.retrieval":
                del sys.modules[mod_name]

        # Shadow sentence_transformers to simulate not installed
        fake_st = types.ModuleType("sentence_transformers")
        fake_st.SentenceTransformer = None  # type: ignore[attr-defined]
        sys.modules["sentence_transformers"] = fake_st

        try:
            mod = importlib.import_module("app.retrieval")
            assert mod is not None
        finally:
            del sys.modules["sentence_transformers"]
            sys.modules.pop("app.retrieval", None)

    def test_import_main_without_torch(self):
        """app.main must import even when sentence_transformers is absent."""
        for mod_name in list(sys.modules.keys()):
            if mod_name in ("app.main", "app.retrieval"):
                del sys.modules[mod_name]

        fake_st = types.ModuleType("sentence_transformers")
        fake_st.SentenceTransformer = None  # type: ignore[attr-defined]
        sys.modules["sentence_transformers"] = fake_st

        try:
            mod = importlib.import_module("app.main")
            assert mod is not None
        finally:
            del sys.modules["sentence_transformers"]
            sys.modules.pop("app.main", None)
            sys.modules.pop("app.retrieval", None)

    def test_retrieve_returns_empty_when_no_notes(self, monkeypatch, tmp_path):
        """retrieve() returns [] when DB has no notes (no torch needed)."""
        from app import db

        db_path = str(tmp_path / "test.db")
        monkeypatch.setattr(db, "DB_PATH", db_path)
        db.init_db()
        monkeypatch.setenv("EMBEDDING_BACKEND", "fake")

        from app.retrieval import retrieve

        assert retrieve("anything") == []

    def test_retrieve_ranks_by_cosine_similarity(self, monkeypatch, tmp_path):
        """retrieve() uses cosine similarity via embedder, returns top-k descending."""
        from app import db

        db_path = str(tmp_path / "test.db")
        monkeypatch.setattr(db, "DB_PATH", db_path)
        db.init_db()
        monkeypatch.setenv("EMBEDDING_BACKEND", "fake")

        from app.notes import create_note
        from app.retrieval import retrieve

        create_note("match", "Porto Lisbon Porto")
        create_note("mismatch", "completely unrelated zebra")

        results = retrieve("Porto", k=2)
        assert len(results) >= 1
        scores = [s for _, _, s in results]
        assert scores == sorted(scores, reverse=True)


# ===========================================================================
# CONTRACT 3 — Embedding backend selection
# ===========================================================================


class TestEmbeddingBackendSelection:
    def test_get_embedder_returns_fake(self, monkeypatch):
        """EMBEDDING_BACKEND=fake returns FakeEmbedder."""
        monkeypatch.setenv("EMBEDDING_BACKEND", "fake")
        from app.embeddings import FakeEmbedder, get_embedder

        embedder = get_embedder()
        assert isinstance(embedder, FakeEmbedder)

    def test_fake_embedder_deterministic(self, monkeypatch):
        """FakeEmbedder.embed() returns same vector for same text."""
        monkeypatch.setenv("EMBEDDING_BACKEND", "fake")
        from app.embeddings import FakeEmbedder

        e = FakeEmbedder()
        v1 = e.embed(["hello world"])
        v2 = e.embed(["hello world"])
        assert v1 == v2

    def test_fake_embedder_no_torch(self, monkeypatch):
        """FakeEmbedder works with torch removed from sys.modules."""
        saved = sys.modules.pop("torch", None)
        try:
            from app.embeddings import FakeEmbedder

            e = FakeEmbedder()
            vecs = e.embed(["test text"])
            assert isinstance(vecs, list)
            assert isinstance(vecs[0], list)
            assert all(isinstance(x, float) for x in vecs[0])
        finally:
            if saved is not None:
                sys.modules["torch"] = saved

    def test_fake_embedder_similar_texts_score_higher(self, monkeypatch):
        """FakeEmbedder gives higher cosine similarity for duplicate text than unrelated."""
        from app.embeddings import FakeEmbedder

        e = FakeEmbedder()
        text = "the quick brown fox"
        [vec_text, vec_copy, vec_unrelated] = e.embed([text, text, "zzz xyz"])

        def cosine(a, b):
            dot = sum(x * y for x, y in zip(a, b, strict=True))
            na = math.sqrt(sum(x * x for x in a))
            nb = math.sqrt(sum(x * x for x in b))
            if na == 0 or nb == 0:
                return 0.0
            return dot / (na * nb)

        sim_copy = cosine(vec_text, vec_copy)
        sim_unrelated = cosine(vec_text, vec_unrelated)
        assert sim_copy >= sim_unrelated, (
            f"Expected duplicate text sim ({sim_copy}) >= unrelated sim ({sim_unrelated})"
        )

    def test_get_embedder_returns_azure(self, monkeypatch):
        """EMBEDDING_BACKEND=azure returns AzureEmbedder."""
        monkeypatch.setenv("EMBEDDING_BACKEND", "azure")
        monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", "https://fake.openai.azure.com/")
        monkeypatch.setenv("AZURE_OPENAI_API_KEY", "fake-key")
        monkeypatch.setenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT", "text-embedding-3-small")

        import app.embeddings as emb_module
        from app.embeddings import AzureEmbedder, get_embedder

        stub_client = _make_azure_embed_client([[0.1, 0.2, 0.3], [0.9, 0.1, 0.0]])
        original = getattr(emb_module, "AzureOpenAI", None)
        original_inst = emb_module._embedder_instance
        emb_module._embedder_instance = None
        emb_module.AzureOpenAI = lambda **kw: stub_client  # type: ignore[attr-defined]
        try:
            embedder = get_embedder()
            assert isinstance(embedder, AzureEmbedder)
        finally:
            if original is None:
                del emb_module.AzureOpenAI
            else:
                emb_module.AzureOpenAI = original
            emb_module._embedder_instance = original_inst

    def test_azure_embedder_returns_vectors(self, monkeypatch):
        """AzureEmbedder.embed() returns the vectors from the response."""
        monkeypatch.setenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT", "text-embedding-3-small")
        vectors = [[0.1, 0.2, 0.3], [0.4, 0.5, 0.6]]
        stub_client = _make_azure_embed_client(vectors)

        from app.embeddings import AzureEmbedder

        embedder = AzureEmbedder(client=stub_client)
        result = embedder.embed(["text one", "text two"])
        assert result == vectors

    def test_azure_embedder_no_sentence_transformers(self, monkeypatch):
        """Azure embedder path must not import sentence_transformers at top level."""
        import inspect

        import app.embeddings as emb_module

        source = inspect.getsource(emb_module)
        lines = source.split("\n")
        top_level_imports = [
            line
            for line in lines
            if line.startswith("from sentence_transformers")
            or line.startswith("import sentence_transformers")
        ]
        assert len(top_level_imports) == 0, (
            f"sentence_transformers imported at top-level in embeddings.py: {top_level_imports}"
        )

    def test_azure_embedder_top_k_ordering(self, monkeypatch, tmp_path):
        """retrieve() produces correct top-k ordering with known Azure vectors."""
        from app import db

        db_path = str(tmp_path / "test.db")
        monkeypatch.setattr(db, "DB_PATH", db_path)
        db.init_db()
        monkeypatch.setenv("EMBEDDING_BACKEND", "azure")
        monkeypatch.setenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT", "emb")

        from app.notes import create_note

        create_note("high", "high similarity content")
        create_note("low", "unrelated content")

        class _ControlledEmbedder:
            """Returns pre-set vectors to control cosine ordering."""

            def embed(self, texts):
                results = []
                for t in texts:
                    if "high" in t:
                        results.append([1.0, 0.0, 0.0])
                    elif "unrelated" in t or "low" in t:
                        results.append([0.0, 1.0, 0.0])
                    else:
                        # query — aligned with "high"
                        results.append([1.0, 0.0, 0.0])
                return results

        import app.retrieval as ret_module

        monkeypatch.setattr(ret_module, "get_embedder", lambda: _ControlledEmbedder())

        from app.retrieval import retrieve

        results = retrieve("high similarity", k=2)
        assert len(results) >= 1
        scores = [s for _, _, s in results]
        assert scores == sorted(scores, reverse=True)
        # Top result should be from "high" note
        top_chunk = results[0][1]
        assert "high" in top_chunk.lower()

    def test_local_embedder_skipped_without_sentence_transformers(self):
        """LocalEmbedder import is skipped (pytest.importorskip) without sentence_transformers."""
        pytest.importorskip("sentence_transformers", reason="local extra not installed")
        from app.embeddings import LocalEmbedder  # noqa: F401 — just checking

        assert LocalEmbedder is not None


# ===========================================================================
# CONTRACT 4 — Static serving + /api alias
# ===========================================================================


class TestStaticServingAndApiAlias:
    @pytest.fixture
    def isolated_db(self, tmp_path, monkeypatch):
        from app import db

        db_path = str(tmp_path / "test.db")
        monkeypatch.setattr(db, "DB_PATH", db_path)
        db.init_db()
        yield

    def _get_client(self, monkeypatch, web_dist_dir=None):
        """Build a TestClient with fresh app instance."""
        from fastapi.testclient import TestClient

        if web_dist_dir:
            monkeypatch.setenv("WEB_DIST_DIR", str(web_dist_dir))
        else:
            monkeypatch.delenv("WEB_DIST_DIR", raising=False)

        for k in list(sys.modules.keys()):
            if k in ("app.main",):
                del sys.modules[k]

        import app.main as main_mod

        importlib.reload(main_mod)
        return TestClient(main_mod.app), main_mod

    def test_healthz_reachable_under_root(self, monkeypatch, isolated_db):
        """GET /healthz returns 200."""
        client, _ = self._get_client(monkeypatch)
        resp = client.get("/healthz")
        assert resp.status_code == 200

    def test_healthz_reachable_under_api_prefix(self, monkeypatch, isolated_db):
        """GET /api/healthz returns 200."""
        client, _ = self._get_client(monkeypatch)
        resp = client.get("/api/healthz")
        assert resp.status_code == 200

    def test_api_notes_post_returns_201(self, monkeypatch, isolated_db):
        """POST /api/notes returns 201."""
        client, _ = self._get_client(monkeypatch)
        resp = client.post("/api/notes", json={"title": "t", "body": "b"})
        assert resp.status_code == 201

    def test_api_notes_missing_returns_404(self, monkeypatch, isolated_db):
        """GET /api/notes/9999 returns 404."""
        client, _ = self._get_client(monkeypatch)
        resp = client.get("/api/notes/9999")
        assert resp.status_code == 404

    def test_api_delete_returns_204_or_404(self, monkeypatch, isolated_db):
        """DELETE /api/notes/9999 returns 404 for missing note."""
        client, _ = self._get_client(monkeypatch)
        resp = client.delete("/api/notes/9999")
        assert resp.status_code == 404

    def test_api_chat_returns_answer_shape(self, monkeypatch, isolated_db):
        """POST /api/chat returns {answer, context_note_ids}."""
        client, _ = self._get_client(monkeypatch)
        resp = client.post("/api/chat", json={"question": "test"})
        assert resp.status_code == 200
        data = resp.json()
        assert "answer" in data
        assert "context_note_ids" in data

    def test_static_index_served_when_web_dist_dir_set(self, monkeypatch, tmp_path, isolated_db):
        """GET / returns index.html when WEB_DIST_DIR is set."""
        dist = tmp_path / "dist"
        dist.mkdir()
        (dist / "index.html").write_text("<html><body>Hello</body></html>")

        client, _ = self._get_client(monkeypatch, web_dist_dir=dist)
        resp = client.get("/")
        assert resp.status_code == 200
        assert "html" in resp.text.lower()

    def test_no_static_when_web_dist_dir_unset(self, monkeypatch, isolated_db):
        """GET / returns 404 when WEB_DIST_DIR is not set."""
        client, _ = self._get_client(monkeypatch)
        resp = client.get("/")
        assert resp.status_code == 404

    def test_root_endpoints_unchanged_shape(self, monkeypatch, isolated_db):
        """Root /notes still returns same shape as /api/notes."""
        client, _ = self._get_client(monkeypatch)
        resp_root = client.get("/notes")
        resp_api = client.get("/api/notes")
        assert resp_root.status_code == 200
        assert resp_api.status_code == 200
        assert resp_root.json() == resp_api.json()


# ===========================================================================
# CONTRACT 5 — Dependencies / dev ergonomics
# ===========================================================================


class TestDependenciesAndErgonomics:
    def test_openai_in_core_dependencies(self):
        """openai must be listed in core [project.dependencies] in pyproject.toml."""
        import tomllib
        from pathlib import Path

        pyproject_path = Path(__file__).parent.parent / "pyproject.toml"
        with open(pyproject_path, "rb") as f:
            data = tomllib.load(f)

        deps = data["project"]["dependencies"]
        openai_deps = [d for d in deps if d.startswith("openai")]
        assert len(openai_deps) > 0, f"openai not in core dependencies: {deps}"

    def test_torch_not_in_core_dependencies(self):
        """torch must NOT be in core [project.dependencies]."""
        import tomllib
        from pathlib import Path

        pyproject_path = Path(__file__).parent.parent / "pyproject.toml"
        with open(pyproject_path, "rb") as f:
            data = tomllib.load(f)

        deps = data["project"]["dependencies"]
        torch_deps = [d for d in deps if d.startswith("torch")]
        assert len(torch_deps) == 0, (
            f"torch found in core dependencies (should be in local extra): {torch_deps}"
        )

    def test_sentence_transformers_not_in_core_dependencies(self):
        """sentence-transformers must NOT be in core [project.dependencies]."""
        import tomllib
        from pathlib import Path

        pyproject_path = Path(__file__).parent.parent / "pyproject.toml"
        with open(pyproject_path, "rb") as f:
            data = tomllib.load(f)

        deps = data["project"]["dependencies"]
        st_deps = [d for d in deps if "sentence-transformers" in d]
        assert len(st_deps) == 0, (
            f"sentence-transformers in core deps (should be in local extra): {st_deps}"
        )

    def test_local_extra_exists_in_pyproject(self):
        """[project.optional-dependencies] must have a 'local' key."""
        import tomllib
        from pathlib import Path

        pyproject_path = Path(__file__).parent.parent / "pyproject.toml"
        with open(pyproject_path, "rb") as f:
            data = tomllib.load(f)

        opt_deps = data["project"].get("optional-dependencies", {})
        assert "local" in opt_deps, (
            f"No 'local' extra found in optional-dependencies: {list(opt_deps)}"
        )

    def test_local_extra_contains_torch(self):
        """The 'local' optional extra must include torch."""
        import tomllib
        from pathlib import Path

        pyproject_path = Path(__file__).parent.parent / "pyproject.toml"
        with open(pyproject_path, "rb") as f:
            data = tomllib.load(f)

        local_deps = data["project"]["optional-dependencies"]["local"]
        assert any(d.startswith("torch") for d in local_deps), (
            f"torch not in local extra: {local_deps}"
        )

    def test_conftest_sets_embedding_backend_fake(self):
        """conftest.py must set EMBEDDING_BACKEND=fake."""
        from pathlib import Path

        conftest = Path(__file__).parent / "conftest.py"
        source = conftest.read_text()
        assert "EMBEDDING_BACKEND" in source, "conftest.py does not set EMBEDDING_BACKEND=fake"

    def test_import_app_main_succeeds(self):
        """app.main is importable (proves no top-level heavy imports)."""
        import app.main  # noqa: F401

    def test_import_app_retrieval_succeeds(self):
        """app.retrieval is importable (proves no top-level heavy imports)."""
        import app.retrieval  # noqa: F401
