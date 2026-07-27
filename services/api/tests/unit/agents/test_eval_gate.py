from app.agents.eval_gate import combine_eval_gate_result, run_llm_judge
from app.agents.schemas import DeterministicCheckResult, EvalJudgeResult
from tests.fakes import FakeLLMClient


def _judge(faithfulness=0.9, coverage=0.9, clarity=0.9) -> EvalJudgeResult:
    return EvalJudgeResult(faithfulness=faithfulness, coverage=coverage, clarity=clarity, rationale="ok")


def _clean_deterministic() -> DeterministicCheckResult:
    return DeterministicCheckResult(citations_ok=True, links_ok=True)


def test_passes_when_everything_clears_the_bar():
    result = combine_eval_gate_result(_clean_deterministic(), _judge())
    assert result.passed is True
    assert result.failing_reasons == []


def test_fails_on_missing_citations_even_with_high_judge_scores():
    deterministic = DeterministicCheckResult(
        citations_ok=False, links_ok=True, missing_citation_claims=["the sky is made of glass"]
    )
    result = combine_eval_gate_result(deterministic, _judge())
    assert result.passed is False
    assert any("missing citations" in r for r in result.failing_reasons)


def test_fails_on_broken_links():
    deterministic = DeterministicCheckResult(citations_ok=True, links_ok=False, broken_links=["./nope.md"])
    result = combine_eval_gate_result(deterministic, _judge())
    assert result.passed is False
    assert any("broken links" in r for r in result.failing_reasons)


def test_fails_when_any_judge_dimension_below_threshold():
    result = combine_eval_gate_result(_clean_deterministic(), _judge(faithfulness=0.4))
    assert result.passed is False
    assert any("faithfulness" in r for r in result.failing_reasons)


def test_to_dict_round_trips_key_fields():
    result = combine_eval_gate_result(_clean_deterministic(), _judge())
    data = result.to_dict()
    assert data["passed"] is True
    assert data["faithfulness"] == 0.9


def test_run_llm_judge_parses_valid_json_response():
    fake = FakeLLMClient(
        responses={
            "reasoning": ['{"faithfulness": 0.8, "coverage": 0.7, "clarity": 0.9, "rationale": "solid"}']
        }
    )

    result = run_llm_judge(fake, doc_content="the doc", source_context=[{"chunk_id": "c1", "doc_path": "a.py", "content": "code"}])

    assert result.faithfulness == 0.8
    assert result.rationale == "solid"
    assert fake.calls[0][0] == "reasoning"


def test_run_llm_judge_fails_closed_on_unparseable_response():
    fake = FakeLLMClient(responses={"reasoning": ["not json"]})

    result = run_llm_judge(fake, doc_content="the doc", source_context=[])

    assert result.faithfulness == 0.0
    assert result.coverage == 0.0
    assert result.clarity == 0.0
