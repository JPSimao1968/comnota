"""Tests for the streaming chat endpoint — contract assertion #1 (stream tests).

FAKE_LLM is forced to 1 in conftest.py so no model is loaded.
"""
from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app import db


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    """Give each test its own temp SQLite database."""
    db_path = str(tmp_path / "test.db")
    monkeypatch.setattr(db, "DB_PATH", db_path)
    db.init_db()
    yield


@pytest.fixture
def client(isolated_db):
    return TestClient(app)


def _parse_sse_events(raw: bytes) -> list[dict]:
    """Parse raw SSE bytes into a list of decoded JSON event objects."""
    events = []
    for line in raw.decode().splitlines():
        line = line.strip()
        if line.startswith("data: "):
            payload = line[len("data: "):]
            events.append(json.loads(payload))
    return events


# ---------------------------------------------------------------------------
# Contract: POST /chat/stream returns 200 with text/event-stream
# ---------------------------------------------------------------------------

def test_chat_stream_status_and_content_type(client):
    """POST /chat/stream returns HTTP 200 with content-type text/event-stream."""
    with client.stream("POST", "/chat/stream", json={"question": "Where am I from?"}) as resp:
        assert resp.status_code == 200
        assert "text/event-stream" in resp.headers["content-type"]


# ---------------------------------------------------------------------------
# Contract: body contains at least one context event
# ---------------------------------------------------------------------------

def test_chat_stream_has_context_event(client):
    """Streamed body contains at least one event with type=='context'."""
    with client.stream("POST", "/chat/stream", json={"question": "Where am I from?"}) as resp:
        events = _parse_sse_events(resp.read())

    context_events = [e for e in events if e.get("type") == "context"]
    assert len(context_events) >= 1, f"No context event found. Events: {events}"


# ---------------------------------------------------------------------------
# Contract: body contains at least one token event
# ---------------------------------------------------------------------------

def test_chat_stream_has_token_event(client):
    """Streamed body contains at least one event with type=='token'."""
    with client.stream("POST", "/chat/stream", json={"question": "Where am I from?"}) as resp:
        events = _parse_sse_events(resp.read())

    token_events = [e for e in events if e.get("type") == "token"]
    assert len(token_events) >= 1, f"No token event found. Events: {events}"


# ---------------------------------------------------------------------------
# Contract: last event is type=='done'
# ---------------------------------------------------------------------------

def test_chat_stream_ends_with_done(client):
    """Last event in the stream has type=='done'."""
    with client.stream("POST", "/chat/stream", json={"question": "Where am I from?"}) as resp:
        events = _parse_sse_events(resp.read())

    assert len(events) > 0, "No events received at all"
    assert events[-1].get("type") == "done", (
        f"Last event was not 'done'. Events: {events}"
    )


# ---------------------------------------------------------------------------
# Contract: POST /chat (sync) still works unchanged
# ---------------------------------------------------------------------------

def test_sync_chat_endpoint_unchanged(client):
    """POST /chat still returns {answer, context_note_ids} with no change."""
    resp = client.post("/chat", json={"question": "test question"})
    assert resp.status_code == 200
    data = resp.json()
    assert "answer" in data
    assert "context_note_ids" in data
    assert isinstance(data["context_note_ids"], list)
