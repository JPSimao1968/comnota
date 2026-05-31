"""Tag extraction from note bodies."""

import re


def parseNoteTags(body: str) -> list[str]:
    """Extract #hashtag-style tags from body text.

    Returns lowercase, deduplicated tags in order of first appearance,
    with the leading '#' stripped.

    Example:
        >>> parseNoteTags("Read more about #Python and #python")
        ['python']
    """
    raw = re.findall(r"#([A-Za-z0-9_]+)", body)
    seen: set[str] = set()
    result: list[str] = []
    for tag in raw:
        normalized = tag.lower()
        if normalized not in seen:
            seen.add(normalized)
            result.append(normalized)
    return result
