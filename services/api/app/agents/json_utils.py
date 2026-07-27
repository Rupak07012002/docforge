from __future__ import annotations

import json
import re

_CODE_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


def parse_json_response(text: str) -> dict:
    """Best-effort JSON parsing of an LLM's text response: strips markdown
    code fences if the model wrapped its output in one, then parses. Raises
    ValueError (not the underlying JSONDecodeError) so callers have one
    exception type to catch regardless of what went wrong upstream."""
    cleaned = _CODE_FENCE_RE.sub("", text).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise ValueError(f"model response was not valid JSON: {exc}") from exc
