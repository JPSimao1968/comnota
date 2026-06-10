"""FastAPI application and route definitions."""

from __future__ import annotations

import json
import os

from fastapi import APIRouter, FastAPI, HTTPException, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app import db
from app.chat import answer, answer_stream
from app.notes import create_note, delete_note, get_note, list_notes

app = FastAPI(title="comnota")

# Ensure the DB schema is in place when the app starts.
db.init_db()


# ---------------------------------------------------------------------------
# Request / response models
# ---------------------------------------------------------------------------


class NoteCreate(BaseModel):
    title: str
    body: str


class ChatRequest(BaseModel):
    question: str


# ---------------------------------------------------------------------------
# Routes (defined on a router so they can be mounted twice)
# ---------------------------------------------------------------------------

router = APIRouter()


@router.get("/healthz")
def healthz():
    return {"status": "ok"}


@router.post("/notes", status_code=201)
def create(payload: NoteCreate):
    return create_note(payload.title, payload.body)


@router.get("/notes")
def list_all():
    return list_notes()


@router.get("/notes/{note_id}")
def get_one(note_id: int):
    note = get_note(note_id)
    if note is None:
        raise HTTPException(status_code=404, detail="Note not found")
    return note


@router.delete("/notes/{note_id}", status_code=204)
def delete(note_id: int):
    deleted = delete_note(note_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Note not found")
    return Response(status_code=204)


@router.post("/chat")
def chat(payload: ChatRequest):
    return answer(payload.question)


@router.post("/chat/stream")
def chat_stream(payload: ChatRequest):
    def generate():
        for event in answer_stream(payload.question):
            yield f"data: {json.dumps(event)}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")


# Mount at both root and /api prefix.
app.include_router(router)
app.include_router(router, prefix="/api")

# ---------------------------------------------------------------------------
# Optional static file serving (single-container mode)
# ---------------------------------------------------------------------------
# Mounted LAST so the API routes take precedence.

_web_dist_dir = os.environ.get("WEB_DIST_DIR", "")
if _web_dist_dir and os.path.isdir(_web_dist_dir):
    from fastapi.staticfiles import StaticFiles  # noqa: PLC0415

    app.mount("/", StaticFiles(directory=_web_dist_dir, html=True), name="static")
