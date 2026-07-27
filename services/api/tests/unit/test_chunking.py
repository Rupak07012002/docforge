from app.ingestion.chunking.code import chunk_code, language_for_path
from app.ingestion.chunking.markdown import chunk_markdown

PY_SOURCE = '''\
"""Module docstring."""

import os


def top_level_function(x):
    return x + 1


class Greeter:
    def __init__(self, name):
        self.name = name

    def greet(self):
        return f"hello {self.name}"
'''


def test_language_for_path():
    assert language_for_path("app/main.py") == "python"
    assert language_for_path("app/main.ts") == "typescript"
    assert language_for_path("README.md") is None


def test_chunk_code_python_covers_functions_and_methods():
    chunks = chunk_code(PY_SOURCE, "python")
    names = {c.symbol_name for c in chunks}

    assert names == {"top_level_function", "Greeter", "__init__", "greet"}

    top_level = next(c for c in chunks if c.symbol_name == "top_level_function")
    assert top_level.chunk_type == "function"
    assert "return x + 1" in top_level.content

    greeter = next(c for c in chunks if c.symbol_name == "Greeter")
    assert greeter.chunk_type == "class"
    assert "def greet" in greeter.content


def test_chunk_code_unsupported_language_falls_back_to_whole_file():
    chunks = chunk_code("some content\nwith two lines\n", None)
    assert len(chunks) == 1
    assert chunks[0].chunk_type == "module"
    assert chunks[0].symbol_name is None


def test_chunk_code_is_deterministic():
    assert chunk_code(PY_SOURCE, "python") == chunk_code(PY_SOURCE, "python")


MARKDOWN_SOURCE = """\
Intro paragraph before any heading.

# Title

Some intro text.

## Section A

Content A.

## Section B

Content B.
"""


def test_chunk_markdown_splits_by_heading():
    chunks = chunk_markdown(MARKDOWN_SOURCE)
    titles = [c.title for c in chunks]

    assert titles == [None, "Title", "Section A", "Section B"]
    section_a = next(c for c in chunks if c.title == "Section A")
    assert "Content A." in section_a.content


def test_chunk_markdown_without_headings_returns_single_chunk():
    chunks = chunk_markdown("just a paragraph, no headings\n")
    assert len(chunks) == 1
    assert chunks[0].title is None
