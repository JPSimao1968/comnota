"""Chat logic: retrieve context then ask the LLM."""
from __future__ import annotations

import re
from typing import Iterator

from app.llm import get_llm
from app.notes import list_notes
from app.retrieval import retrieve

PROMPT_TEMPLATE = """\
You are a precise assistant that answers questions about a user's personal notes.

Perspective rule (critical):
- The notes were written by the user, in the first person. Inside the notes, "I", "me", "my", and "mine" refer to the USER, not to you.
- Address the user in the second person. Say "you", "your", "yours" — never "I", "me", "my" — when describing the user's own life, name, actions, or opinions.

Other rules:
- Only use the notes shown below. Do not use prior knowledge.
- If the notes do not contain the answer, reply exactly: "I don't see that in your notes."
- Quote short snippets when helpful. Keep the answer concise (1-3 sentences).

---
Example 1:
Notes:
[1] my name is Ricardo
Question: what's my name?
Answer: Your name is Ricardo.

Example 2:
Notes:
[1] I'm from Porto
[2] I love seafood
Question: where am I from?
Answer: You're from Porto.

Example 3:
Notes:
[1] my favorite food is bacalhau
Question: what's my favorite color?
Answer: I don't see that in your notes.
---

Now answer the user's question.

Notes:
{notes_section}

Question: {question}
Answer:"""


_OVERVIEW_PATTERNS = re.compile(
    r"\b(summari[sz]e|summary|list|overview|"
    r"all my notes|all of my notes|"
    r"what notes do i have|what's in my notes|whats in my notes|"
    r"what have i (written|noted|saved)|"
    r"show me (my )?notes|"
    r"recap)\b",
    re.IGNORECASE,
)


def _is_overview_query(question: str) -> bool:
    return bool(_OVERVIEW_PATTERNS.search(question))


OVERVIEW_PROMPT_TEMPLATE = """\
You are a precise assistant that summarizes a user's personal notes.

Rules:
- The notes below were written by the user, in the first person. "I" / "my" / "me" inside a note refer to the user, not to you.
- Address the user in the second person. Say "you" / "your" — never "I" / "my" — when describing the user's own life.
- Base your answer only on the notes shown. Do not invent details.
- Be organized: when listing/summarizing, group related notes and keep it concise (3-6 short sentences or bullets).

User's notes:
{notes_section}

Question: {question}
Answer:"""


def answer(question: str) -> dict:
    """Route to overview or specific path based on intent.

    Returns {"answer": str, "context_note_ids": list[int]}.
    """
    if _is_overview_query(question):
        notes = list_notes()
        if not notes:
            return {"answer": "You don't have any notes yet.", "context_note_ids": []}
        notes_section = "\n".join(
            f"- [{n['id']}] {n['title']}: {n['body']}" for n in notes
        )
        prompt = OVERVIEW_PROMPT_TEMPLATE.format(
            notes_section=notes_section, question=question
        )
        llm = get_llm()
        response_text = llm.complete(prompt)
        return {
            "answer": response_text,
            "context_note_ids": [n["id"] for n in notes],
        }

    # Specific path — existing top-k retrieval, k bumped 3 → 5
    hits = retrieve(question, k=5)
    notes_lines = "\n".join(
        f"[{i + 1}] {chunk}" for i, (_, chunk, _) in enumerate(hits)
    )
    prompt = PROMPT_TEMPLATE.format(notes_section=notes_lines, question=question)

    llm = get_llm()
    response_text = llm.complete(prompt)

    seen: set[int] = set()
    context_ids: list[int] = []
    for note_id, _, _ in hits:
        if note_id not in seen:
            seen.add(note_id)
            context_ids.append(note_id)

    return {"answer": response_text, "context_note_ids": context_ids}


def answer_stream(question: str) -> Iterator[dict]:
    """Stream answer as a sequence of typed events.

    Yields:
      {"type": "context", "context_note_ids": [...]}
      {"type": "token", "text": chunk} — one or more
      {"type": "done"}

    On error:
      {"type": "error", "message": str}
    """
    try:
        if _is_overview_query(question):
            notes = list_notes()
            if not notes:
                yield {"type": "context", "context_note_ids": []}
                yield {"type": "token", "text": "You don't have any notes yet."}
                yield {"type": "done"}
                return
            notes_section = "\n".join(
                f"- [{n['id']}] {n['title']}: {n['body']}" for n in notes
            )
            prompt = OVERVIEW_PROMPT_TEMPLATE.format(
                notes_section=notes_section, question=question
            )
            yield {"type": "context", "context_note_ids": [n["id"] for n in notes]}
        else:
            hits = retrieve(question, k=5)
            notes_lines = "\n".join(
                f"[{i + 1}] {chunk}" for i, (_, chunk, _) in enumerate(hits)
            )
            prompt = PROMPT_TEMPLATE.format(notes_section=notes_lines, question=question)

            seen: set[int] = set()
            context_ids: list[int] = []
            for note_id, _, _ in hits:
                if note_id not in seen:
                    seen.add(note_id)
                    context_ids.append(note_id)

            yield {"type": "context", "context_note_ids": context_ids}

        llm = get_llm()
        for chunk in llm.complete_stream(prompt):
            yield {"type": "token", "text": chunk}

        yield {"type": "done"}

    except Exception as exc:  # noqa: BLE001
        yield {"type": "error", "message": str(exc)}
