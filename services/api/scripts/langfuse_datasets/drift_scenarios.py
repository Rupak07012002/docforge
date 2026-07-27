from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from scripts.langfuse_datasets.domains import Domain


@dataclass(frozen=True)
class DriftExample:
    scenario: str
    changed_source: str
    citing_doc: str
    verdict: str  # "none" | "minor" | "major"
    is_drift: bool
    reason: str


# --- drift = True -------------------------------------------------------


def _renamed_function(d: Domain) -> DriftExample:
    new_name = f"{d.function}_v2"
    return DriftExample(
        scenario="renamed_function",
        changed_source=f'def {new_name}({d.param}):\n    """{d.behavior.capitalize()}. Renamed from {d.function}."""\n    ...\n',
        citing_doc=f"## {d.module}\n\nCall `{d.function}({d.param})` to {d.behavior}.",
        verdict="major",
        is_drift=True,
        reason=f"the function was renamed to {new_name}; the doc still calls it {d.function}",
    )


def _added_required_parameter(d: Domain) -> DriftExample:
    return DriftExample(
        scenario="added_required_parameter",
        changed_source=(
            f'def {d.function}({d.param}, idempotency_key):\n'
            f'    """{d.behavior.capitalize()}. Now requires idempotency_key to prevent duplicate calls."""\n'
            f"    ...\n"
        ),
        citing_doc=f"## {d.module}\n\nCall `{d.function}({d.param})` - that single argument is all you need.",
        verdict="major",
        is_drift=True,
        reason="a new required parameter was added; the doc's example call would now fail",
    )


def _changed_return_type(d: Domain) -> DriftExample:
    return DriftExample(
        scenario="changed_return_type",
        changed_source=(
            f'def {d.function}({d.param}):\n'
            f'    """{d.behavior.capitalize()}. Returns a Result object with .ok and .error fields."""\n'
            f"    ...\n"
        ),
        citing_doc=f"## {d.module}\n\n`{d.function}` returns `True` on success and `False` on failure.",
        verdict="major",
        is_drift=True,
        reason="the return type changed from a bool to a Result object; the doc describes the old contract",
    )


def _removed_fallback_behavior(d: Domain) -> DriftExample:
    return DriftExample(
        scenario="removed_fallback_behavior",
        changed_source=(
            f'def {d.function}({d.param}):\n'
            f'    """{d.behavior.capitalize()}. Raises ValueError if {d.param} is missing (no default fallback)."""\n'
            f"    ...\n"
        ),
        citing_doc=(
            f"## {d.module}\n\nIf `{d.param}` is omitted, `{d.function}` falls back to a sensible default."
        ),
        verdict="major",
        is_drift=True,
        reason="the documented fallback-to-default behavior was removed in favor of raising an error",
    )


def _changed_default_value(d: Domain) -> DriftExample:
    return DriftExample(
        scenario="changed_default_value",
        changed_source=(
            f'def {d.function}({d.param}, retries=5):\n    """{d.behavior.capitalize()}. Retries up to 5 times."""\n    ...\n'
        ),
        citing_doc=f"## {d.module}\n\n`{d.function}` retries up to 3 times by default.",
        verdict="minor",
        is_drift=True,
        reason="the default retry count changed from 3 to 5; the doc states the old default",
    )


# --- drift = False -------------------------------------------------------


def _pure_reformatting(d: Domain) -> DriftExample:
    return DriftExample(
        scenario="pure_reformatting",
        changed_source=(
            f'def {d.function}(\n    {d.param},\n):\n    """{d.behavior.capitalize()}."""\n    ...\n'
        ),
        citing_doc=f"## {d.module}\n\nCall `{d.function}({d.param})` to {d.behavior}.",
        verdict="none",
        is_drift=False,
        reason="only whitespace/formatting changed; behavior and signature are unchanged",
    )


def _added_type_hints_only(d: Domain) -> DriftExample:
    return DriftExample(
        scenario="added_type_hints_only",
        changed_source=f'def {d.function}({d.param}: str) -> bool:\n    """{d.behavior.capitalize()}."""\n    ...\n',
        citing_doc=f"## {d.module}\n\nCall `{d.function}({d.param})` to {d.behavior}.",
        verdict="none",
        is_drift=False,
        reason="only type annotations were added; the documented behavior still holds",
    )


def _internal_refactor_same_behavior(d: Domain) -> DriftExample:
    return DriftExample(
        scenario="internal_refactor_same_behavior",
        changed_source=(
            f'def {d.function}({d.param}):\n'
            f'    """{d.behavior.capitalize()}."""\n'
            f"    _normalized = _normalize({d.param})  # renamed internal variable\n    ...\n"
        ),
        citing_doc=f"## {d.module}\n\nCall `{d.function}({d.param})` to {d.behavior}.",
        verdict="none",
        is_drift=False,
        reason="an internal variable was renamed; the public contract the doc describes is unchanged",
    )


def _backward_compatible_optional_param(d: Domain) -> DriftExample:
    return DriftExample(
        scenario="backward_compatible_optional_param",
        changed_source=(
            f'def {d.function}({d.param}, dry_run=False):\n'
            f'    """{d.behavior.capitalize()}. dry_run=True skips side effects; defaults to False, preserving prior behavior."""\n'
            f"    ...\n"
        ),
        citing_doc=f"## {d.module}\n\nCall `{d.function}({d.param})` to {d.behavior}.",
        verdict="none",
        is_drift=False,
        reason="a new optional parameter with a backward-compatible default was added; existing usage is still accurate",
    )


def _comment_added_no_code_change(d: Domain) -> DriftExample:
    return DriftExample(
        scenario="comment_added_no_code_change",
        changed_source=(
            f'def {d.function}({d.param}):\n'
            f'    """{d.behavior.capitalize()}."""\n'
            f"    # TODO: consider caching this in a future pass\n    ...\n"
        ),
        citing_doc=f"## {d.module}\n\nCall `{d.function}({d.param})` to {d.behavior}.",
        verdict="none",
        is_drift=False,
        reason="only a comment was added; no behavioral or signature change",
    )


SCENARIOS: list[Callable[[Domain], DriftExample]] = [
    _renamed_function,
    _added_required_parameter,
    _changed_return_type,
    _removed_fallback_behavior,
    _changed_default_value,
    _pure_reformatting,
    _added_type_hints_only,
    _internal_refactor_same_behavior,
    _backward_compatible_optional_param,
    _comment_added_no_code_change,
]
