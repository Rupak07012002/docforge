from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class SearchFilters:
    source_artifact_id: UUID | None = None
    doc_type: str | None = None  # "code" | "markdown"
    language: str | None = None
    chunk_type: str | None = None  # "function" | "class" | "module" | "section"
    path_prefix: str | None = None


@dataclass(frozen=True)
class Citation:
    source_uri: str
    doc_path: str
    symbol_name: str | None
    start_line: int | None
    end_line: int | None

    @property
    def locator(self) -> str:
        if self.start_line is None:
            return self.doc_path
        if self.end_line is None or self.end_line == self.start_line:
            return f"{self.doc_path}#L{self.start_line}"
        return f"{self.doc_path}#L{self.start_line}-L{self.end_line}"


@dataclass(frozen=True)
class SearchResult:
    chunk_id: UUID
    doc_id: UUID
    content: str
    chunk_type: str
    symbol_name: str | None
    score: float
    semantic_rank: int | None
    fulltext_rank: int | None
    citation: Citation
