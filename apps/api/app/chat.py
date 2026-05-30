"""Chat logic: retrieve context then ask the LLM."""
from __future__ import annotations

from app.llm import get_llm
from app.retrieval import retrieve

PROMPT_TEMPLATE = """\
You are a helpful assistant. Answer the user's question using only the notes below.

Notes:
{notes_section}

Question: {question}
Answer:"""


def answer(question: str) -> dict:
    """Retrieve top-3 chunks and ask the LLM.

    Returns {"answer": str, "context_note_ids": list[int]}.
    """
    hits = retrieve(question, k=3)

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
