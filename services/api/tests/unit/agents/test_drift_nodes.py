import json

from app.agents.deps import AgentDeps
from app.agents.drift.classifier import ESCALATION_THRESHOLD
from app.agents.drift.nodes import build_nodes
from tests.fakes import FakeLLMClient

CHANGED = {"chunk_id": "src-1", "doc_path": "payments.py", "symbol_name": "charge", "content": "def charge(): ..."}
CITING = {"chunk_id": "doc-1", "doc_id": "doc-parent-1", "doc_path": "docs/billing.md", "symbol_name": "Billing", "content": "Billing charges customers."}


def _resp(verdict: str, confidence: float) -> str:
    return json.dumps({"verdict": verdict, "confidence": confidence, "reason": "because"})


def test_assess_drift_trusts_confident_haiku_verdict_without_escalating():
    fake = FakeLLMClient(responses={"classify": [_resp("none", 0.95)]})
    nodes = build_nodes(AgentDeps(llm_client=fake))

    result = nodes["assess_drift"]({"changed_chunk": CHANGED, "citing_chunk": CITING})

    assert result["verdict"] == "none"
    assert result["escalated"] is False
    assert result["model_used"] == "classify"
    assert len(fake.calls) == 1  # no escalation call made


def test_assess_drift_escalates_when_haiku_confidence_is_borderline():
    fake = FakeLLMClient(
        responses={
            "classify": [_resp("minor", ESCALATION_THRESHOLD - 0.1)],
            "reasoning": [_resp("major", 0.9)],
        }
    )
    nodes = build_nodes(AgentDeps(llm_client=fake))

    result = nodes["assess_drift"]({"changed_chunk": CHANGED, "citing_chunk": CITING})

    assert result["verdict"] == "major"  # the escalated (reasoning) verdict wins
    assert result["escalated"] is True
    assert result["model_used"] == "reasoning"
    assert [route for route, _ in fake.calls] == ["classify", "reasoning"]


def test_assess_drift_fails_closed_to_major_on_unparseable_output():
    fake = FakeLLMClient(responses={"classify": ["garbage, not json"]})
    nodes = build_nodes(AgentDeps(llm_client=fake))

    result = nodes["assess_drift"]({"changed_chunk": CHANGED, "citing_chunk": CITING})

    # confidence 0.0 on a parse failure is itself below threshold, so it escalates...
    assert result["escalated"] is True


def test_score_maps_verdict_to_numeric_drift_score():
    nodes = build_nodes(AgentDeps(llm_client=FakeLLMClient()))

    assert nodes["score"]({"verdict": "none"})["drift_score"] == 0.0
    assert nodes["score"]({"verdict": "minor"})["drift_score"] == 0.5
    assert nodes["score"]({"verdict": "major"})["drift_score"] == 1.0


def test_flag_or_pass_skips_review_task_when_drift_score_is_zero():
    nodes = build_nodes(AgentDeps(llm_client=FakeLLMClient()))

    result = nodes["flag_or_pass"](
        {
            "citing_chunk": CITING,
            "changed_chunk": CHANGED,
            "verdict": "none",
            "confidence": 0.95,
            "reason": "matches",
            "drift_score": 0.0,
            "escalated": False,
            "model_used": "classify",
        }
    )

    assert result["results"][0]["flagged"] is False
    assert result["results"][0]["review_task_id"] is None
