import json
from contextlib import contextmanager

import pytest

from app.evaluation import agent_eval
from tests.fakes import FakeLLMClient


class _FakeItem:
    def __init__(self, item_id, input_data, expected_output):
        self.id = item_id
        self.input = input_data
        self.expected_output = expected_output

    @contextmanager
    def observe(self, run_name):
        yield "fake-trace-id"


class _FakeDataset:
    def __init__(self, items):
        self.items = items


def _drift_input():
    return {"changed_source_content": "a", "citing_doc_content": "b", "citing_doc_path": "p"}


def test_run_drift_eval_computes_precision_recall_f1(monkeypatch):
    items = [
        _FakeItem("1", _drift_input(), {"is_drift": True}),  # -> predicted drift: true positive
        _FakeItem("2", _drift_input(), {"is_drift": True}),  # -> predicted none: false negative
        _FakeItem("3", _drift_input(), {"is_drift": False}),  # -> predicted drift: false positive
        _FakeItem("4", _drift_input(), {"is_drift": False}),  # -> predicted none: true negative
    ]
    monkeypatch.setattr(agent_eval.langfuse_client, "get_dataset", lambda name: _FakeDataset(items))
    monkeypatch.setattr(agent_eval.langfuse_client, "score", lambda **kwargs: None)

    responses = [
        json.dumps({"verdict": "major", "confidence": 0.9, "reason": "x"}),
        json.dumps({"verdict": "none", "confidence": 0.9, "reason": "x"}),
        json.dumps({"verdict": "minor", "confidence": 0.9, "reason": "x"}),
        json.dumps({"verdict": "none", "confidence": 0.9, "reason": "x"}),
    ]
    fake = FakeLLMClient(responses={"classify": responses})

    report = agent_eval.run_drift_eval(fake, run_name="test-run")

    assert (report.tp, report.fp, report.tn, report.fn) == (1, 1, 1, 1)
    assert report.precision == pytest.approx(0.5)
    assert report.recall == pytest.approx(0.5)
    assert report.f1 == pytest.approx(0.5)
    assert report.accuracy == pytest.approx(0.5)


def test_run_drift_eval_perfect_classifier_scores_f1_of_one(monkeypatch):
    items = [
        _FakeItem("1", _drift_input(), {"is_drift": True}),
        _FakeItem("2", _drift_input(), {"is_drift": False}),
    ]
    monkeypatch.setattr(agent_eval.langfuse_client, "get_dataset", lambda name: _FakeDataset(items))
    monkeypatch.setattr(agent_eval.langfuse_client, "score", lambda **kwargs: None)

    responses = [
        json.dumps({"verdict": "major", "confidence": 0.9, "reason": "x"}),
        json.dumps({"verdict": "none", "confidence": 0.9, "reason": "x"}),
    ]
    fake = FakeLLMClient(responses={"classify": responses})

    report = agent_eval.run_drift_eval(fake, run_name="test-run")

    assert report.f1 == pytest.approx(1.0)
    assert report.accuracy == pytest.approx(1.0)


def test_run_faithfulness_eval_computes_separation(monkeypatch):
    good_item = _FakeItem(
        "g1",
        {"draft_section": {"title": "T", "content": "accurate content", "claims": []}, "source_content": "source"},
        {"label": "good"},
    )
    bad_item = _FakeItem(
        "b1",
        {"draft_section": {"title": "T", "content": "bad content", "claims": []}, "source_content": "source"},
        {"label": "bad"},
    )

    def fake_get_dataset(name):
        if name == agent_eval.GENERATE_DATASET_NAME:
            return _FakeDataset([good_item, bad_item])
        return _FakeDataset([])

    monkeypatch.setattr(agent_eval.langfuse_client, "get_dataset", fake_get_dataset)
    monkeypatch.setattr(agent_eval.langfuse_client, "score", lambda **kwargs: None)

    responses = [
        json.dumps({"faithfulness": 0.9, "coverage": 0.9, "clarity": 0.9, "rationale": "good"}),
        json.dumps({"faithfulness": 0.2, "coverage": 0.5, "clarity": 0.5, "rationale": "bad"}),
    ]
    fake = FakeLLMClient(responses={"reasoning": responses})

    report = agent_eval.run_faithfulness_eval(fake, run_name="test-run")

    assert report.n == 2
    assert report.mean_faithfulness_good == pytest.approx(0.9)
    assert report.mean_faithfulness_bad == pytest.approx(0.2)
    assert report.separation == pytest.approx(0.7)


def test_check_regressions_passes_when_scores_meet_baseline():
    drift_report = agent_eval.DriftEvalReport(n=10, tp=8, fp=1, tn=1, fn=0, precision=0.9, recall=1.0, f1=0.95, accuracy=0.9)
    faithfulness_report = agent_eval.FaithfulnessEvalReport(
        n=10, mean_faithfulness_good=0.9, mean_faithfulness_bad=0.2, separation=0.7
    )
    baseline = {
        "drift_f1": 0.85,
        "faithfulness_separation": 0.5,
        "max_regression": {"drift_f1": 0.05, "faithfulness_separation": 0.1},
    }

    assert agent_eval.check_regressions(drift_report, faithfulness_report, baseline) == []


def test_check_regressions_flags_drift_f1_regression():
    drift_report = agent_eval.DriftEvalReport(n=10, tp=4, fp=3, tn=2, fn=1, precision=0.57, recall=0.8, f1=0.6, accuracy=0.6)
    faithfulness_report = agent_eval.FaithfulnessEvalReport(
        n=10, mean_faithfulness_good=0.9, mean_faithfulness_bad=0.2, separation=0.7
    )
    baseline = {
        "drift_f1": 0.85,
        "faithfulness_separation": 0.5,
        "max_regression": {"drift_f1": 0.05, "faithfulness_separation": 0.1},
    }

    failures = agent_eval.check_regressions(drift_report, faithfulness_report, baseline)
    assert len(failures) == 1
    assert "drift-F1" in failures[0]


def test_check_regressions_flags_faithfulness_regression():
    drift_report = agent_eval.DriftEvalReport(n=10, tp=8, fp=1, tn=1, fn=0, precision=0.9, recall=1.0, f1=0.95, accuracy=0.9)
    faithfulness_report = agent_eval.FaithfulnessEvalReport(
        n=10, mean_faithfulness_good=0.5, mean_faithfulness_bad=0.45, separation=0.05
    )
    baseline = {
        "drift_f1": 0.85,
        "faithfulness_separation": 0.5,
        "max_regression": {"drift_f1": 0.05, "faithfulness_separation": 0.1},
    }

    failures = agent_eval.check_regressions(drift_report, faithfulness_report, baseline)
    assert len(failures) == 1
    assert "faithfulness separation" in failures[0]


def test_check_regressions_within_allowed_margin_passes():
    # 0.82 is below the 0.85 baseline but within the 0.05 allowed regression margin
    drift_report = agent_eval.DriftEvalReport(n=10, tp=7, fp=1, tn=1, fn=1, precision=0.875, recall=0.875, f1=0.82, accuracy=0.8)
    faithfulness_report = agent_eval.FaithfulnessEvalReport(
        n=10, mean_faithfulness_good=0.85, mean_faithfulness_bad=0.4, separation=0.45
    )
    baseline = {
        "drift_f1": 0.85,
        "faithfulness_separation": 0.5,
        "max_regression": {"drift_f1": 0.05, "faithfulness_separation": 0.1},
    }

    assert agent_eval.check_regressions(drift_report, faithfulness_report, baseline) == []
