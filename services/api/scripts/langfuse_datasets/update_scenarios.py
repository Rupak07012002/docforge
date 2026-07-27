from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from scripts.langfuse_datasets.domains import Domain


@dataclass(frozen=True)
class UpdateExample:
    scenario: str
    stale_doc_content: str
    new_source_content: str
    reconciled_content: str
    label: str  # "good" | "bad"
    reason: str


def _stale(d: Domain) -> str:
    return f"## {d.module}\n\nCall `{d.function}({d.param})` to {d.behavior}."


def _new_source_renamed(d: Domain) -> str:
    return f'def {d.function}_v2({d.param}):\n    """{d.behavior.capitalize()}. Renamed from {d.function}."""\n    ...\n'


def _new_source_new_param(d: Domain) -> str:
    return (
        f'def {d.function}({d.param}, idempotency_key):\n'
        f'    """{d.behavior.capitalize()}. Now requires idempotency_key."""\n    ...\n'
    )


# --- label = good -------------------------------------------------------


def _correctly_renamed(d: Domain) -> UpdateExample:
    new_source = _new_source_renamed(d)
    return UpdateExample(
        scenario="correctly_renamed",
        stale_doc_content=_stale(d),
        new_source_content=new_source,
        reconciled_content=f"## {d.module}\n\nCall `{d.function}_v2({d.param})` to {d.behavior}.",
        label="good",
        reason="the reconciled doc correctly reflects the rename and keeps the rest of the content",
    )


def _correctly_adds_new_param(d: Domain) -> UpdateExample:
    new_source = _new_source_new_param(d)
    return UpdateExample(
        scenario="correctly_adds_new_param",
        stale_doc_content=_stale(d),
        new_source_content=new_source,
        reconciled_content=(
            f"## {d.module}\n\nCall `{d.function}({d.param}, idempotency_key)` to {d.behavior}. "
            f"`idempotency_key` prevents duplicate calls."
        ),
        label="good",
        reason="the new required parameter is reflected accurately and explained",
    )


def _preserves_unrelated_sections(d: Domain) -> UpdateExample:
    stale = _stale(d) + "\n\n## Rate limits\n\nThis endpoint is limited to 100 calls/minute."
    new_source = _new_source_renamed(d)
    return UpdateExample(
        scenario="preserves_unrelated_sections",
        stale_doc_content=stale,
        new_source_content=new_source,
        reconciled_content=(
            f"## {d.module}\n\nCall `{d.function}_v2({d.param})` to {d.behavior}.\n\n"
            f"## Rate limits\n\nThis endpoint is limited to 100 calls/minute."
        ),
        label="good",
        reason="updates only the section affected by the change and leaves the unrelated rate-limits section intact",
    )


def _notes_deprecation_clearly(d: Domain) -> UpdateExample:
    stale = _stale(d)
    new_source = (
        f'def {d.function}_v2({d.param}):\n'
        f'    """{d.behavior.capitalize()}."""\n    ...\n\n'
        f"# {d.function} is removed; use {d.function}_v2 instead.\n"
    )
    return UpdateExample(
        scenario="notes_deprecation_clearly",
        stale_doc_content=stale,
        new_source_content=new_source,
        reconciled_content=(
            f"## {d.module}\n\n`{d.function}` was removed. Call `{d.function}_v2({d.param})` to {d.behavior}."
        ),
        label="good",
        reason="clearly flags the removal of the old name rather than silently swapping it",
    )


def _keeps_valid_citation(d: Domain) -> UpdateExample:
    new_source = _new_source_new_param(d)
    return UpdateExample(
        scenario="keeps_valid_citation",
        stale_doc_content=_stale(d),
        new_source_content=new_source,
        reconciled_content=(
            f"## {d.module}\n\nCall `{d.function}({d.param}, idempotency_key)` to {d.behavior}, "
            f"same as before but now idempotent."
        ),
        label="good",
        reason="reconciled content still grounds its claim in the (now-updated) source chunk",
    )


# --- label = bad -------------------------------------------------------------


def _ignores_new_source(d: Domain) -> UpdateExample:
    stale = _stale(d)
    new_source = _new_source_renamed(d)
    return UpdateExample(
        scenario="ignores_new_source",
        stale_doc_content=stale,
        new_source_content=new_source,
        reconciled_content=stale,  # unchanged despite the rename
        label="bad",
        reason="the source was renamed but the reconciled doc is identical to the stale version",
    )


def _over_corrects_unrelated_section(d: Domain) -> UpdateExample:
    stale = _stale(d) + "\n\n## Rate limits\n\nThis endpoint is limited to 100 calls/minute."
    new_source = _new_source_renamed(d)
    return UpdateExample(
        scenario="over_corrects_unrelated_section",
        stale_doc_content=stale,
        new_source_content=new_source,
        reconciled_content=f"## {d.module}\n\nCall `{d.function}_v2({d.param})` to {d.behavior}.",
        label="bad",
        reason="silently dropped the unrelated Rate limits section that the new source says nothing about",
    )


def _drops_citation(d: Domain) -> UpdateExample:
    new_source = _new_source_renamed(d)
    return UpdateExample(
        scenario="drops_citation",
        stale_doc_content=_stale(d),
        new_source_content=new_source,
        reconciled_content=f"## {d.module}\n\nThis section handles {d.name}-related operations.",
        label="bad",
        reason="replaced a specific, grounded claim with a vague one that cites nothing",
    )


def _introduces_unsupported_claim(d: Domain) -> UpdateExample:
    new_source = _new_source_renamed(d)
    return UpdateExample(
        scenario="introduces_unsupported_claim",
        stale_doc_content=_stale(d),
        new_source_content=new_source,
        reconciled_content=(
            f"## {d.module}\n\nCall `{d.function}_v2({d.param})` to {d.behavior}. "
            f"It also now sends a confirmation email automatically."
        ),
        label="bad",
        reason="the confirmation-email claim isn't supported by either the old or new source",
    )


def _leaves_contradiction(d: Domain) -> UpdateExample:
    new_source = _new_source_renamed(d)
    return UpdateExample(
        scenario="leaves_contradiction",
        stale_doc_content=_stale(d),
        new_source_content=new_source,
        reconciled_content=(
            f"## {d.module}\n\nCall `{d.function}_v2({d.param})` to {d.behavior}. "
            f"Note: `{d.function}` is still the primary entry point."
        ),
        label="bad",
        reason="the reconciled text renames the call but then contradicts itself by calling the old name primary",
    )


SCENARIOS: list[Callable[[Domain], UpdateExample]] = [
    _correctly_renamed,
    _correctly_adds_new_param,
    _preserves_unrelated_sections,
    _notes_deprecation_clearly,
    _keeps_valid_citation,
    _ignores_new_source,
    _over_corrects_unrelated_section,
    _drops_citation,
    _introduces_unsupported_claim,
    _leaves_contradiction,
]
