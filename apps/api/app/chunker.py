"""Text chunking utilities."""

import re

CHUNK_MAX_CHARS = 400


def split_into_chunks(text: str) -> list[str]:
    """Split text into chunks suitable for BM25 indexing.

    Strategy:
    1. Split on double-newlines to get paragraphs.
    2. Any paragraph exceeding CHUNK_MAX_CHARS is further split on
       sentence boundaries (period/exclamation/question followed by
       whitespace or end-of-string).
    3. Empty strings are discarded.
    """
    paragraphs = [p.strip() for p in text.split("\n\n")]
    chunks: list[str] = []
    for para in paragraphs:
        if not para:
            continue
        if len(para) <= CHUNK_MAX_CHARS:
            chunks.append(para)
        else:
            sentences = re.split(r"(?<=[.!?])\s+", para)
            current = ""
            for sentence in sentences:
                if not sentence:
                    continue
                if current and len(current) + 1 + len(sentence) > CHUNK_MAX_CHARS:
                    chunks.append(current.strip())
                    current = sentence
                else:
                    current = (current + " " + sentence).strip() if current else sentence
            if current:
                chunks.append(current.strip())
    return [c for c in chunks if c]
