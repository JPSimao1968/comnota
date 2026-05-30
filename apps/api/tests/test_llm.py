"""Tests for the LLM module — contract assertions #3 and #5."""
import importlib
import os
import sys

import pytest


# ---------------------------------------------------------------------------
# Contract assertion #3: TransformersLLM exists, OllamaLLM is gone,
# FakeLLM exists, get_llm() returns a cached singleton when FAKE_LLM != 1.
# ---------------------------------------------------------------------------

def test_fake_llm_exists():
    """FakeLLM class is importable from app.llm."""
    from app.llm import FakeLLM
    assert FakeLLM is not None


def test_transformers_llm_exists():
    """TransformersLLM class is importable from app.llm."""
    from app.llm import TransformersLLM
    assert TransformersLLM is not None


def test_ollama_llm_does_not_exist():
    """OllamaLLM must not be present in app.llm."""
    import app.llm as llm_module
    assert not hasattr(llm_module, "OllamaLLM"), (
        "OllamaLLM should have been removed from app.llm"
    )


def test_no_ollama_import_in_llm():
    """The llm module source must not reference 'ollama' anywhere."""
    import inspect
    import app.llm as llm_module
    source = inspect.getsource(llm_module)
    assert "ollama" not in source.lower(), (
        "app/llm.py still references 'ollama'"
    )


def test_get_llm_returns_fake_when_env_set(monkeypatch):
    """With FAKE_LLM=1, get_llm() returns a FakeLLM instance."""
    monkeypatch.setenv("FAKE_LLM", "1")
    # Re-import to pick up env var (module is already loaded, so call directly)
    from app.llm import get_llm, FakeLLM
    llm = get_llm()
    assert isinstance(llm, FakeLLM)


def test_get_llm_caching(monkeypatch):
    """Two consecutive get_llm() calls without FAKE_LLM return the same object."""
    monkeypatch.delenv("FAKE_LLM", raising=False)
    monkeypatch.setenv("FAKE_LLM", "0")

    # We need to reload the module so the singleton state is clean for this test.
    # We patch TransformersLLM.__init__ so it doesn't actually load a model.
    from app import llm as llm_module

    # Patch TransformersLLM to avoid real model loading in tests
    original_init = llm_module.TransformersLLM.__init__

    class _FakeTransformers(llm_module.TransformersLLM):
        def __init__(self):
            # Skip actual model loading
            self._loaded = True

        def complete(self, prompt: str) -> str:
            return "fake-transformers"

    # Replace the cached singleton
    original_llm = llm_module._llm
    llm_module._llm = None  # reset singleton

    monkeypatch.setattr(llm_module, "TransformersLLM", _FakeTransformers)

    try:
        first = llm_module.get_llm()
        second = llm_module.get_llm()
        assert first is second, "get_llm() must return the same cached singleton"
    finally:
        # Restore original state
        llm_module._llm = original_llm
        llm_module.TransformersLLM = llm_module.TransformersLLM  # no-op, just for clarity


# ---------------------------------------------------------------------------
# Contract assertion #5: FAKE_LLM=1 returns deterministic FakeLLM string.
# ---------------------------------------------------------------------------

def test_fake_llm_complete_returns_deterministic_string():
    """FakeLLM.complete() returns the known deterministic canned string."""
    from app.llm import FakeLLM, FAKE_RESPONSE
    llm = FakeLLM()
    result = llm.complete("any prompt")
    assert result == FAKE_RESPONSE


def test_fake_llm_response_is_not_empty():
    """FakeLLM response is non-empty."""
    from app.llm import FakeLLM
    llm = FakeLLM()
    assert len(llm.complete("anything")) > 0
