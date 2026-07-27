from __future__ import annotations

import pathlib
from dataclasses import dataclass
from typing import Any

from tree_sitter_language_pack import get_parser

LANGUAGE_BY_EXTENSION: dict[str, str] = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".mjs": "javascript",
    ".ts": "typescript",
    ".tsx": "tsx",
    ".go": "go",
    ".rs": "rust",
    ".java": "java",
}

# node type -> chunk_type, per tree-sitter grammar.
CHUNK_NODE_TYPES: dict[str, dict[str, str]] = {
    "python": {
        "function_definition": "function",
        "class_definition": "class",
    },
    "javascript": {
        "function_declaration": "function",
        "class_declaration": "class",
        "method_definition": "function",
    },
    "typescript": {
        "function_declaration": "function",
        "class_declaration": "class",
        "method_definition": "function",
        "interface_declaration": "class",
    },
    "tsx": {
        "function_declaration": "function",
        "class_declaration": "class",
        "method_definition": "function",
        "interface_declaration": "class",
    },
    "go": {
        "function_declaration": "function",
        "method_declaration": "function",
        "type_declaration": "class",
    },
    "rust": {
        "function_item": "function",
        "impl_item": "class",
        "struct_item": "class",
    },
    "java": {
        "method_declaration": "function",
        "class_declaration": "class",
        "interface_declaration": "class",
    },
}

# Node types whose bodies we descend into to find nested chunks (methods
# inside classes/impls). Everything else that matches CHUNK_NODE_TYPES is
# treated as a leaf and not descended into further.
CONTAINER_NODE_TYPES: dict[str, set[str]] = {
    "python": {"class_definition"},
    "javascript": {"class_declaration"},
    "typescript": {"class_declaration", "interface_declaration"},
    "tsx": {"class_declaration", "interface_declaration"},
    "go": {"type_declaration"},
    "rust": {"impl_item", "struct_item"},
    "java": {"class_declaration", "interface_declaration"},
}


@dataclass(frozen=True)
class CodeChunk:
    symbol_name: str | None
    chunk_type: str  # "function" | "class" | "module"
    content: str
    start_line: int
    end_line: int


def language_for_path(path: str) -> str | None:
    return LANGUAGE_BY_EXTENSION.get(pathlib.Path(path).suffix.lower())


def chunk_code(source: str, language: str | None) -> list[CodeChunk]:
    node_types = CHUNK_NODE_TYPES.get(language or "")
    if not node_types:
        return [_whole_file_chunk(source)]

    parser = get_parser(language)  # type: ignore[arg-type]
    source_bytes = source.encode("utf-8")
    tree = parser.parse(source_bytes)
    container_types = CONTAINER_NODE_TYPES.get(language, set())

    chunks: list[CodeChunk] = []

    def walk(node: Any) -> None:
        for child in node.children:
            kind = node_types.get(child.type)
            if kind is not None:
                chunks.append(_make_chunk(child, kind, source_bytes))
                if child.type in container_types:
                    walk(child)
            else:
                walk(child)

    walk(tree.root_node)

    if not chunks:
        return [_whole_file_chunk(source)]
    return chunks


def _make_chunk(node: Any, kind: str, source_bytes: bytes) -> CodeChunk:
    name_node = node.child_by_field_name("name")
    symbol_name = (
        source_bytes[name_node.start_byte : name_node.end_byte].decode("utf-8")
        if name_node is not None
        else None
    )
    content = source_bytes[node.start_byte : node.end_byte].decode("utf-8")
    return CodeChunk(
        symbol_name=symbol_name,
        chunk_type=kind,
        content=content,
        start_line=node.start_point[0] + 1,
        end_line=node.end_point[0] + 1,
    )


def _whole_file_chunk(source: str) -> CodeChunk:
    return CodeChunk(
        symbol_name=None,
        chunk_type="module",
        content=source,
        start_line=1,
        end_line=source.count("\n") + 1,
    )
