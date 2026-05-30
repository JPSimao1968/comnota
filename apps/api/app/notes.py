"""CRUD operations for notes over SQLite."""
from __future__ import annotations

import datetime

from app import db
from app.tags import parseNoteTags


def _row_to_dict(row: db.sqlite3.Row) -> dict:
    d = dict(row)
    # tags stored as comma-separated string; expose as list
    raw_tags = d.get("tags", "")
    d["tags"] = [t for t in raw_tags.split(",") if t] if raw_tags else []
    return d


def create_note(title: str, body: str) -> dict:
    """Insert a new note and return it as a dict."""
    tags = parseNoteTags(body)
    tags_str = ",".join(tags)
    created_at = datetime.datetime.utcnow().isoformat()
    with db.get_connection() as conn:
        cursor = conn.execute(
            "INSERT INTO notes (title, body, tags, created_at) VALUES (?, ?, ?, ?)",
            (title, body, tags_str, created_at),
        )
        conn.commit()
        note_id = cursor.lastrowid
    return get_note(note_id)


def list_notes() -> list[dict]:
    """Return all notes, newest first."""
    with db.get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM notes ORDER BY created_at DESC"
        ).fetchall()
    return [_row_to_dict(r) for r in rows]


def get_note(note_id: int) -> dict | None:
    """Return a single note by ID, or None if not found."""
    with db.get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM notes WHERE id = ?", (note_id,)
        ).fetchone()
    if row is None:
        return None
    return _row_to_dict(row)


def delete_note(note_id: int) -> bool:
    """Delete a note by ID. Returns True if deleted, False if not found."""
    with db.get_connection() as conn:
        cursor = conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))
        conn.commit()
    return cursor.rowcount > 0
