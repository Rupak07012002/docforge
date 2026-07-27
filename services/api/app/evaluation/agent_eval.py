"""CI eval gate: runs docforge's DriftDetect and Generate/UpdatePropose
logic against the labeled Langfuse datasets (see
scripts/seed_langfuse_datasets.py) and computes:

- drift-F1: precision/recall/F1 of DriftDetect's is_drift call against the
  true/false labels in docforge-drift-eval.
- faithfulness separation: how well the eval_gate LLM judge's faithfulness
  score discriminates "good" from "bad" labeled drafts in
  docforge-generate-eval + docforge-update-eval (mean_good - mean_bad).
  This catches regressions in either direction - the judge getting
  stricter on good drafts, or laxer on bad ones - not just an absolute
  score dropping.

Both metrics are compared against a checked-in baseline (eval/agent_eval_baseline.json);
main() exits non-zero if either regresses beyond its allowed margin, which
is what services/api/../.github/workflows/agent-eval.yml gates on.

Usage:
    uv run python -m app.evaluation.agent_eval [--skip-langfuse-link] [--baseline PATH]
"""

from __future__ import annotations

import argparse
import json
import logging
import pathlib
from dataclasses import dataclass
from datetime import UTC, datetime

from app.agents.drift.classifier import classify_drift
from app.agents.eval_gate import run_llm_judge
from app.core.langfuse import langfuse_client
from app.core.llm import LLMClient

logger = logging.getLogger("docforge.evaluation.agent_eval")

DEFAULT_BASELINE_PATH = (
    pathlib.Path(__file__).resolve().parents[2] / "eval" / "agent_eval_baseline.json"
)

DRIFT_DATASET_NAME = "docforge-drift-eval"
GENERATE_DATASET_NAME = "docforge-generate-eval"
UPDATE_DATASET_NAME = "docforge-update-eval"


@dataclass(frozen=True)
class DriftEvalReport:
    n: int
    tp: int
    fp: int
    tn: int
    fn: int
    precision: float
    recall: float
    f1: float
    accuracy: float


@dataclass(frozen=True)
class FaithfulnessEvalReport:
    n: int
    mean_faithfulness_good: float
    mean_faithfulness_bad: float
    separation: float


def _link_to_langfuse(item, run_name: str, score_name: str, score_value: float) -> None:
    """Best-effort: links this dataset item's evaluation back to Langfuse as
    a scored dataset run. Never blocks the eval itself - if the installed
    SDK version's dataset-run API differs, this logs and moves on rather
    than failing the whole CI gate over an SDK surface mismatch."""
    try:
        with item.observe(run_name=run_name) as trace_id:
            pass
        langfuse_client.score(trace_id=trace_id, name=score_name, value=score_value)
    except Exception:
        logger.warning(
            "could not link dataset item %s to Langfuse run %r", getattr(item, "id", "?"), run_name,
            exc_info=True,
        )


def run_drift_eval(
    llm_client: LLMClient, *, run_name: str, dataset_name: str = DRIFT_DATASET_NAME, link_to_langfuse: bool = True
) -> DriftEvalReport:
    dataset = langfuse_client.get_dataset(dataset_name)

    tp = fp = tn = fn = 0
    for item in dataset.items:
        expected_is_drift = bool(item.expected_output["is_drift"])
        result = classify_drift(
            llm_client,
            source_content=item.input["changed_source_content"],
            doc_content=item.input["citing_doc_content"],
            doc_path=item.input["citing_doc_path"],
        )
        predicted_is_drift = result["verdict"] != "none"

        if predicted_is_drift and expected_is_drift:
            tp += 1
        elif predicted_is_drift and not expected_is_drift:
            fp += 1
        elif not predicted_is_drift and not expected_is_drift:
            tn += 1
        else:
            fn += 1

        if link_to_langfuse:
            correct = 1.0 if predicted_is_drift == expected_is_drift else 0.0
            _link_to_langfuse(item, run_name, "drift_correct", correct)

    n = len(dataset.items)
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    accuracy = (tp + tn) / n if n else 0.0

    return DriftEvalReport(n=n, tp=tp, fp=fp, tn=tn, fn=fn, precision=precision, recall=recall, f1=f1, accuracy=accuracy)


def _extract_doc_and_source(dataset_name: str, input_data: dict) -> tuple[str, list[dict]]:
    if dataset_name == GENERATE_DATASET_NAME:
        section = input_data["draft_section"]
        doc_content = f"## {section['title']}\n\n{section['content']}"
        source_context = [{"chunk_id": "chunk-1", "doc_path": "source", "content": input_data["source_content"]}]
    else:
        doc_content = input_data["reconciled_content"]
        source_context = [
            {"chunk_id": "chunk-1", "doc_path": "source", "content": input_data["new_source_content"]}
        ]
    return doc_content, source_context


def run_faithfulness_eval(
    llm_client: LLMClient,
    *,
    run_name: str,
    dataset_names: tuple[str, ...] = (GENERATE_DATASET_NAME, UPDATE_DATASET_NAME),
    link_to_langfuse: bool = True,
) -> FaithfulnessEvalReport:
    good_scores: list[float] = []
    bad_scores: list[float] = []

    for dataset_name in dataset_names:
        dataset = langfuse_client.get_dataset(dataset_name)
        for item in dataset.items:
            label = item.expected_output["label"]
            doc_content, source_context = _extract_doc_and_source(dataset_name, item.input)
            judge = run_llm_judge(llm_client, doc_content=doc_content, source_context=source_context)

            (good_scores if label == "good" else bad_scores).append(judge.faithfulness)
            if link_to_langfuse:
                _link_to_langfuse(item, run_name, "judge_faithfulness", judge.faithfulness)

    mean_good = sum(good_scores) / len(good_scores) if good_scores else 0.0
    mean_bad = sum(bad_scores) / len(bad_scores) if bad_scores else 0.0

    return FaithfulnessEvalReport(
        n=len(good_scores) + len(bad_scores),
        mean_faithfulness_good=mean_good,
        mean_faithfulness_bad=mean_bad,
        separation=mean_good - mean_bad,
    )


def check_regressions(
    drift_report: DriftEvalReport, faithfulness_report: FaithfulnessEvalReport, baseline: dict
) -> list[str]:
    """Pure comparison against the checked-in baseline, split out from
    main() so the gating logic is unit-testable without mocking Langfuse,
    an LLM client, or argv."""
    failures: list[str] = []

    min_drift_f1 = baseline["drift_f1"] - baseline["max_regression"]["drift_f1"]
    if drift_report.f1 < min_drift_f1:
        failures.append(
            f"drift-F1 {drift_report.f1:.3f} is below the allowed floor {min_drift_f1:.3f} "
            f"(baseline {baseline['drift_f1']:.3f})"
        )

    min_separation = baseline["faithfulness_separation"] - baseline["max_regression"]["faithfulness_separation"]
    if faithfulness_report.separation < min_separation:
        failures.append(
            f"faithfulness separation {faithfulness_report.separation:.3f} is below the allowed floor "
            f"{min_separation:.3f} (baseline {baseline['faithfulness_separation']:.3f})"
        )

    return failures


def main() -> None:
    parser = argparse.ArgumentParser(description="docforge agent eval gate (drift-F1 + faithfulness).")
    parser.add_argument("--baseline", type=pathlib.Path, default=DEFAULT_BASELINE_PATH)
    parser.add_argument("--run-name", default=f"ci-{datetime.now(UTC).isoformat(timespec='seconds')}")
    parser.add_argument(
        "--skip-langfuse-link",
        action="store_true",
        help="Compute metrics without writing dataset runs back to Langfuse.",
    )
    args = parser.parse_args()

    llm_client = LLMClient()
    link = not args.skip_langfuse_link

    drift_report = run_drift_eval(llm_client, run_name=args.run_name, link_to_langfuse=link)
    faithfulness_report = run_faithfulness_eval(llm_client, run_name=args.run_name, link_to_langfuse=link)

    print(
        f"drift-F1: {drift_report.f1:.3f}  "
        f"(precision={drift_report.precision:.3f} recall={drift_report.recall:.3f} "
        f"accuracy={drift_report.accuracy:.3f} n={drift_report.n})"
    )
    print(
        f"faithfulness separation: {faithfulness_report.separation:.3f}  "
        f"(good={faithfulness_report.mean_faithfulness_good:.3f} "
        f"bad={faithfulness_report.mean_faithfulness_bad:.3f} n={faithfulness_report.n})"
    )

    baseline = json.loads(args.baseline.read_text())
    failures = check_regressions(drift_report, faithfulness_report, baseline)

    if failures:
        print("\nEVAL GATE FAILED:")
        for failure in failures:
            print(f"  - {failure}")
        raise SystemExit(1)

    print("\nEval gate passed.")


if __name__ == "__main__":
    main()
