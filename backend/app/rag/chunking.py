from __future__ import annotations

import re


_heading_re = re.compile(r"^(#{1,6})\\s+(.+)$", re.MULTILINE)


def chunk_markdown(text: str, max_chars: int = 1200) -> list[tuple[str | None, str]]:
    """
    Very small chunker:
    - split by markdown headings, keep a section_path like "H1 > H2"
    - then pack into <= max_chars chunks
    Returns: list of (section_path, chunk_text)
    """
    headings = [(m.start(), len(m.group(1)), m.group(2).strip()) for m in _heading_re.finditer(text)]
    if not headings:
        return [(None, text.strip())] if text.strip() else []

    segments: list[tuple[str, str]] = []
    stack: list[str] = []
    for i, (pos, level, title) in enumerate(headings):
        next_pos = headings[i + 1][0] if i + 1 < len(headings) else len(text)
        content = text[pos:next_pos].strip()
        if not content:
            continue
        while len(stack) >= level:
            stack.pop()
        stack.append(title)
        section_path = " > ".join(stack)
        segments.append((section_path, content))

    packed: list[tuple[str | None, str]] = []
    for section_path, content in segments:
        start = 0
        while start < len(content):
            piece = content[start : start + max_chars].strip()
            if piece:
                packed.append((section_path, piece))
            start += max_chars
    return packed

