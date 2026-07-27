from __future__ import annotations

from app.agents.json_utils import parse_json_response
from app.core.llm import LLMClient, LLMRoute

# Below this classifier confidence, the Haiku verdict is treated as
# borderline and re-checked with the reasoning model. Keeping this high
# means most checks stay cheap: escalation only fires when the classifier
# itself isn't sure.
ESCALATION_THRESHOLD = 0.75

DRIFT_SYSTEM_PROMPT = """You are checking whether a documentation excerpt still accurately describes the
current source code it cites. Respond with ONLY JSON (no markdown fences):
{"verdict": "none"|"minor"|"major", "confidence": <0.0-1.0>, "reason": "<one sentence>"}
- none: the doc still accurately describes the source
- minor: small discrepancies; not misleading but could be tightened
- major: the doc makes a claim the current source contradicts or no longer supports
Be honest about confidence - if you're unsure, use a LOWER confidence rather than guessing "none"."""


def classify_drift(
    llm_client: LLMClient, *, source_content: str, doc_content: str, doc_path: str
) -> dict:
    """Haiku-classifier-first, escalating to the reasoning model only when
    the classifier itself is unsure. Pulled out of the graph node so it's
    directly callable from the eval harness (drift-F1) without needing a
    DB, a checkpointer, or the rest of the graph.

    Returns {"verdict", "confidence", "reason", "escalated", "model_used"}.
    """
    result = _classify_once("classify", llm_client, source_content, doc_content, doc_path)
    model_used = "classify"
    escalated = result["confidence"] < ESCALATION_THRESHOLD
    if escalated:
        result = _classify_once("reasoning", llm_client, source_content, doc_content, doc_path)
        model_used = "reasoning"

    return {**result, "escalated": escalated, "model_used": model_used}


def _classify_once(
    route: LLMRoute, llm_client: LLMClient, source_content: str, doc_content: str, doc_path: str
) -> dict:
    messages = [
        {"role": "system", "content": DRIFT_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"SOURCE (current):\n{source_content}\n\n"
                f"DOCUMENTATION EXCERPT (citing this source, from {doc_path}):\n{doc_content}"
            ),
        },
    ]
    raw = llm_client.complete(route, messages)
    try:
        data = parse_json_response(raw)
        return {
            "verdict": data.get("verdict", "major"),
            "confidence": float(data.get("confidence", 0.0)),
            "reason": data.get("reason", ""),
        }
    except (ValueError, TypeError):
        return {"verdict": "major", "confidence": 0.0, "reason": "classifier output unparseable"}
