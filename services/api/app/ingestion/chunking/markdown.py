from __future__ import annotations

import re
from dataclasses import dataclass

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")


@dataclass(frozen=True)
class MarkdownChunk:
    title: str | None
    content: str
    start_line: int
    end_line: int


def chunk_markdown(source: str) -> list[MarkdownChunk]:
    lines = source.splitlines()
    headings = [(i, m.group(2).strip()) for i, line in enumerate(lines) if (m := _HEADING_RE.match(line))]

    if not headings:
        return [MarkdownChunk(title=None, content=source.strip(), start_line=1, end_line=max(len(lines), 1))]

    chunks: list[MarkdownChunk] = []

    first_heading_line = headings[0][0]
    if first_heading_line > 0:
        preamble = "\n".join(lines[:first_heading_line]).strip()
        if preamble:
            chunks.append(MarkdownChunk(title=None, content=preamble, start_line=1, end_line=first_heading_line))

    for idx, (start, title) in enumerate(headings):
        end = headings[idx + 1][0] if idx + 1 < len(headings) else len(lines)
        content = "\n".join(lines[start:end]).strip()
        if content:
            chunks.append(MarkdownChunk(title=title, content=content, start_line=start + 1, end_line=end))

    return chunks
