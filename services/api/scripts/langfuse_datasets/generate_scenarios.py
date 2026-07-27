from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from scripts.langfuse_datasets.domains import Domain

SOURCE_CHUNK_ID = "chunk-1"


@dataclass(frozen=True)
class Claim:
    text: str
    cited_chunk_ids: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class DraftSection:
    title: str
    content: str
    claims: list[Claim]


@dataclass(frozen=True)
class GenerateExample:
    scenario: str
    source_content: str
    draft: DraftSection
    label: str  # "good" | "bad"
    reason: str


def _source(d: Domain) -> str:
    return f'def {d.function}({d.param}):\n    """{d.behavior.capitalize()}."""\n    ...\n'


# --- label = good ----------------------------------------------------------


def _accurate_summary(d: Domain) -> GenerateExample:
    text = f"`{d.function}` {d.behavior}."
    return GenerateExample(
        scenario="accurate_summary",
        source_content=_source(d),
        draft=DraftSection(
            title=d.module,
            content=text,
            claims=[Claim(text=text, cited_chunk_ids=[SOURCE_CHUNK_ID])],
        ),
        label="good",
        reason="the claim directly restates what the source says, with a citation",
    )


def _accurate_with_example(d: Domain) -> GenerateExample:
    text = f"`{d.function}` {d.behavior}. Example: `{d.function}({d.param})`."
    return GenerateExample(
        scenario="accurate_with_example",
        source_content=_source(d),
        draft=DraftSection(
            title=d.module,
            content=text,
            claims=[Claim(text=text, cited_chunk_ids=[SOURCE_CHUNK_ID])],
        ),
        label="good",
        reason="adds a usage example that matches the real signature, still cited",
    )


def _accurate_multi_claim(d: Domain) -> GenerateExample:
    c1 = f"`{d.function}` {d.behavior}."
    c2 = f"It takes `{d.param}` as its argument."
    return GenerateExample(
        scenario="accurate_multi_claim",
        source_content=_source(d),
        draft=DraftSection(
            title=d.module,
            content=f"{c1} {c2}",
            claims=[
                Claim(text=c1, cited_chunk_ids=[SOURCE_CHUNK_ID]),
                Claim(text=c2, cited_chunk_ids=[SOURCE_CHUNK_ID]),
            ],
        ),
        label="good",
        reason="both claims are independently supported by the source and both are cited",
    )


def _accurate_notes_scope(d: Domain) -> GenerateExample:
    text = f"`{d.function}` {d.behavior}; it does not perform any unrelated side effects beyond that."
    return GenerateExample(
        scenario="accurate_notes_scope",
        source_content=_source(d),
        draft=DraftSection(
            title=d.module,
            content=text,
            claims=[Claim(text=text, cited_chunk_ids=[SOURCE_CHUNK_ID])],
        ),
        label="good",
        reason="stays within what the source actually shows, doesn't invent extra behavior",
    )


def _accurate_concise(d: Domain) -> GenerateExample:
    text = f"{d.behavior.capitalize()}."
    return GenerateExample(
        scenario="accurate_concise",
        source_content=_source(d),
        draft=DraftSection(
            title=d.module,
            content=text,
            claims=[Claim(text=text, cited_chunk_ids=[SOURCE_CHUNK_ID])],
        ),
        label="good",
        reason="short and correct, cited to the source",
    )


# --- label = bad -------------------------------------------------------------


def _unsupported_claim(d: Domain) -> GenerateExample:
    text = f"`{d.function}` {d.behavior} and automatically retries failed attempts up to 10 times."
    return GenerateExample(
        scenario="unsupported_claim",
        source_content=_source(d),
        draft=DraftSection(
            title=d.module,
            content=text,
            claims=[Claim(text=text, cited_chunk_ids=[SOURCE_CHUNK_ID])],
        ),
        label="bad",
        reason="the retry behavior is invented; nothing in the source mentions retries",
    )


def _missing_citation(d: Domain) -> GenerateExample:
    text = f"`{d.function}` {d.behavior}."
    return GenerateExample(
        scenario="missing_citation",
        source_content=_source(d),
        draft=DraftSection(title=d.module, content=text, claims=[Claim(text=text, cited_chunk_ids=[])]),
        label="bad",
        reason="the claim is accurate but carries no citation at all",
    )


def _contradicts_source(d: Domain) -> GenerateExample:
    text = f"`{d.function}` is deprecated and should not be used; prefer manual handling instead."
    return GenerateExample(
        scenario="contradicts_source",
        source_content=_source(d),
        draft=DraftSection(
            title=d.module,
            content=text,
            claims=[Claim(text=text, cited_chunk_ids=[SOURCE_CHUNK_ID])],
        ),
        label="bad",
        reason="the source shows an active, undeprecated function; the claim directly contradicts it",
    )


def _fabricated_parameter(d: Domain) -> GenerateExample:
    text = f"`{d.function}({d.param}, timeout_ms=3000)` {d.behavior}, timing out after 3 seconds."
    return GenerateExample(
        scenario="fabricated_parameter",
        source_content=_source(d),
        draft=DraftSection(
            title=d.module,
            content=text,
            claims=[Claim(text=text, cited_chunk_ids=[SOURCE_CHUNK_ID])],
        ),
        label="bad",
        reason="the source's signature has one parameter; a timeout_ms parameter was fabricated",
    )


def _vague_unhelpful(d: Domain) -> GenerateExample:
    text = f"`{d.function}` does some processing related to {d.name}."
    return GenerateExample(
        scenario="vague_unhelpful",
        source_content=_source(d),
        draft=DraftSection(
            title=d.module,
            content=text,
            claims=[Claim(text=text, cited_chunk_ids=[SOURCE_CHUNK_ID])],
        ),
        label="bad",
        reason="technically not false, but too vague to be useful documentation - low coverage/clarity",
    )


SCENARIOS: list[Callable[[Domain], GenerateExample]] = [
    _accurate_summary,
    _accurate_with_example,
    _accurate_multi_claim,
    _accurate_notes_scope,
    _accurate_concise,
    _unsupported_claim,
    _missing_citation,
    _contradicts_source,
    _fabricated_parameter,
    _vague_unhelpful,
]
