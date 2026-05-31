"""CRUD endpoint tests for the notes API."""

import pytest
from fastapi.testclient import TestClient

from app import db

# These imports will fail until the modules exist — that's the point (TDD).
from app.main import app


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    """Give each test its own in-memory (tmp) SQLite database."""
    db_path = str(tmp_path / "test.db")
    monkeypatch.setattr(db, "DB_PATH", db_path)
    db.init_db()
    yield


@pytest.fixture
def client(isolated_db):
    return TestClient(app)


# ---------------------------------------------------------------------------
# Healthz
# ---------------------------------------------------------------------------


def test_healthz(client):
    resp = client.get("/healthz")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


# ---------------------------------------------------------------------------
# POST /notes
# ---------------------------------------------------------------------------


def test_create_note_returns_201(client):
    resp = client.post("/notes", json={"title": "My Note", "body": "Hello world"})
    assert resp.status_code == 201


def test_create_note_body_shape(client):
    resp = client.post("/notes", json={"title": "t", "body": "hello #demo world"})
    data = resp.json()
    assert "id" in data
    assert data["title"] == "t"
    assert data["body"] == "hello #demo world"
    assert data["tags"] == ["demo"]
    assert "created_at" in data


def test_create_note_multiple_tags(client):
    resp = client.post(
        "/notes", json={"title": "tag test", "body": "#alpha #beta and #alpha again"}
    )
    assert resp.json()["tags"] == ["alpha", "beta"]


def test_create_note_no_tags(client):
    resp = client.post("/notes", json={"title": "plain", "body": "no hashtags here"})
    assert resp.json()["tags"] == []


def test_create_note_case_insensitive_tags(client):
    resp = client.post("/notes", json={"title": "case", "body": "#Python and #python"})
    assert resp.json()["tags"] == ["python"]


# ---------------------------------------------------------------------------
# GET /notes
# ---------------------------------------------------------------------------


def test_list_notes_empty(client):
    resp = client.get("/notes")
    assert resp.status_code == 200
    assert resp.json() == []


def test_list_notes_returns_all(client):
    client.post("/notes", json={"title": "first", "body": "a"})
    client.post("/notes", json={"title": "second", "body": "b"})
    resp = client.get("/notes")
    assert resp.status_code == 200
    titles = [n["title"] for n in resp.json()]
    assert "first" in titles
    assert "second" in titles


def test_list_notes_newest_first(client):
    client.post("/notes", json={"title": "older", "body": "a"})
    client.post("/notes", json={"title": "newer", "body": "b"})
    notes = client.get("/notes").json()
    assert notes[0]["title"] == "newer"
    assert notes[1]["title"] == "older"


# ---------------------------------------------------------------------------
# GET /notes/{id}
# ---------------------------------------------------------------------------


def test_get_note_by_id(client):
    created = client.post("/notes", json={"title": "specific", "body": "body text"}).json()
    note_id = created["id"]
    resp = client.get(f"/notes/{note_id}")
    assert resp.status_code == 200
    assert resp.json()["id"] == note_id
    assert resp.json()["title"] == "specific"


def test_get_note_not_found(client):
    resp = client.get("/notes/9999")
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# DELETE /notes/{id}
# ---------------------------------------------------------------------------


def test_delete_note_returns_204(client):
    created = client.post("/notes", json={"title": "to delete", "body": "bye"}).json()
    resp = client.delete(f"/notes/{created['id']}")
    assert resp.status_code == 204


def test_delete_note_gone_after_delete(client):
    created = client.post("/notes", json={"title": "gone", "body": "soon"}).json()
    note_id = created["id"]
    client.delete(f"/notes/{note_id}")
    resp = client.get(f"/notes/{note_id}")
    assert resp.status_code == 404


def test_delete_note_not_found(client):
    resp = client.delete("/notes/9999")
    assert resp.status_code == 404


def test_delete_removes_from_list(client):
    created = client.post("/notes", json={"title": "remove me", "body": "x"}).json()
    note_id = created["id"]
    client.delete(f"/notes/{note_id}")
    ids = [n["id"] for n in client.get("/notes").json()]
    assert note_id not in ids
