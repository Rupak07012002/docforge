"""Seeds Langfuse eval datasets for docforge's three agents.

Each dataset is a cross-product of ~10 hand-designed scenario templates x 5
domains = ~50 items, giving real structural variety (renamed functions,
added params, pure refactors, unsupported claims, dropped citations, ...)
without hand-writing 150 examples verbatim. These are synthetic seed
examples, not mined from production traffic - re-label/replace items over
time as real drafts and drift calls come in.

Usage:
    uv run python -m scripts.seed_langfuse_datasets [--dataset generate|drift|update|all] [--dry-run]
"""

from __future__ import annotations

import argparse
from dataclasses import asdict

from app.core.langfuse import langfuse_client
from scripts.langfuse_datasets import drift_scenarios, generate_scenarios, update_scenarios
from scripts.langfuse_datasets.domains import DOMAINS

DATASET_NAMES = {
    "generate": "docforge-generate-eval",
    "drift": "docforge-drift-eval",
    "update": "docforge-update-eval",
}

DATASET_DESCRIPTIONS = {
    "generate": "Labeled good/bad drafts for evaluating the Generate agent's eval_gate faithfulness scoring.",
    "drift": "Labeled true/false drift examples for evaluating DriftDetect's classify+reasoning verdicts.",
    "update": "Labeled good/bad reconciled drafts for evaluating the UpdatePropose agent.",
}


def _build_drift_items() -> list[dict]:
    items = []
    for scenario_fn in drift_scenarios.SCENARIOS:
        for domain in DOMAINS:
            example = scenario_fn(domain)
            items.append(
                {
                    "input": {
                        "changed_source_content": example.changed_source,
                        "citing_doc_content": example.citing_doc,
                        "citing_doc_path": domain.module,
                    },
                    "expected_output": {"verdict": example.verdict, "is_drift": example.is_drift},
                    "metadata": {
                        "scenario": example.scenario,
                        "domain": domain.name,
                        "reason": example.reason,
                    },
                }
            )
    return items


def _build_generate_items() -> list[dict]:
    items = []
    for scenario_fn in generate_scenarios.SCENARIOS:
        for domain in DOMAINS:
            example = scenario_fn(domain)
            items.append(
                {
                    "input": {
                        "source_content": example.source_content,
                        "draft_section": asdict(example.draft),
                    },
                    "expected_output": {"label": example.label},
                    "metadata": {
                        "scenario": example.scenario,
                        "domain": domain.name,
                        "reason": example.reason,
                    },
                }
            )
    return items


def _build_update_items() -> list[dict]:
    items = []
    for scenario_fn in update_scenarios.SCENARIOS:
        for domain in DOMAINS:
            example = scenario_fn(domain)
            items.append(
                {
                    "input": {
                        "stale_doc_content": example.stale_doc_content,
                        "new_source_content": example.new_source_content,
                        "reconciled_content": example.reconciled_content,
                    },
                    "expected_output": {"label": example.label},
                    "metadata": {
                        "scenario": example.scenario,
                        "domain": domain.name,
                        "reason": example.reason,
                    },
                }
            )
    return items


_BUILDERS = {
    "generate": _build_generate_items,
    "drift": _build_drift_items,
    "update": _build_update_items,
}


def seed_dataset(target: str, *, dry_run: bool = False) -> int:
    items = _BUILDERS[target]()
    if dry_run:
        return len(items)

    langfuse_client.create_dataset(
        name=DATASET_NAMES[target],
        description=DATASET_DESCRIPTIONS[target],
        metadata={"agent": target, "seed_version": 1},
    )
    for item in items:
        langfuse_client.create_dataset_item(dataset_name=DATASET_NAMES[target], **item)
    return len(items)


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed Langfuse eval datasets for docforge's agents.")
    parser.add_argument("--dataset", choices=[*DATASET_NAMES, "all"], default="all")
    parser.add_argument(
        "--dry-run", action="store_true", help="Build items and print counts without calling Langfuse."
    )
    args = parser.parse_args()

    targets = list(DATASET_NAMES) if args.dataset == "all" else [args.dataset]
    for target in targets:
        count = seed_dataset(target, dry_run=args.dry_run)
        suffix = " (dry run, nothing pushed)" if args.dry_run else ""
        print(f"{DATASET_NAMES[target]}: {count} items{suffix}")


if __name__ == "__main__":
    main()
