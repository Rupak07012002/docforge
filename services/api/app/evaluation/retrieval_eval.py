from __future__ import annotations

import json
import pathlib
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.evaluation.fixture_corpus import build_fixture_repo
from app.ingestion.connectors.github import GitHubConnector
from app.ingestion.embeddings import EmbeddingClient
from app.ingestion.pipeline import ingest_github_repo
from app.retrieval.schemas import SearchFilters, SearchResult
from app.retrieval.search import hybrid_search

DEFAULT_GOLDEN_SET_PATH = pathlib.Path(__file__).resolve().parents[2] / "eval" / "retrieval_golden_set.json"
DEFAULT_K = 5


@dataclass(frozen=True)
class GoldenExample:
    query: str
    relevant_symbol_names: tuple[str, ...] = ()
    relevant_doc_paths: tuple[str, ...] = ()


@dataclass(frozen=True)
class ExampleOutcome:
    query: str
    hit: bool
    reciprocal_rank: float
    top_result: str | None


@dataclass(frozen=True)
class RetrievalEvalReport:
    n_examples: int
    k: int
    recall_at_k: float
    precision_at_k: float
    mrr: float
    per_example: list[ExampleOutcome] = field(default_factory=list)


def load_golden_set(path: pathlib.Path = DEFAULT_GOLDEN_SET_PATH) -> list[GoldenExample]:
    data = json.loads(path.read_text())
    return [
        GoldenExample(
            query=item["query"],
            relevant_symbol_names=tuple(item.get("relevant_symbol_names", [])),
            relevant_doc_paths=tuple(item.get("relevant_doc_paths", [])),
        )
        for item in data["examples"]
    ]


def _is_relevant(result: SearchResult, example: GoldenExample) -> bool:
    if result.symbol_name and result.symbol_name in example.relevant_symbol_names:
        return True
    return result.citation.doc_path in example.relevant_doc_paths


def evaluate_retrieval(
    session: Session,
    examples: list[GoldenExample],
    *,
    k: int = DEFAULT_K,
    embedding_client: EmbeddingClient | None = None,
    filters: SearchFilters | None = None,
) -> RetrievalEvalReport:
    embedding_client = embedding_client or EmbeddingClient()

    recalls: list[float] = []
    precisions: list[float] = []
    reciprocal_ranks: list[float] = []
    per_example: list[ExampleOutcome] = []

    for example in examples:
        results = hybrid_search(
            session,
            query_text=example.query,
            embedding_client=embedding_client,
            filters=filters,
            limit=k,
        )
        relevant_flags = [_is_relevant(r, example) for r in results]
        hit = any(relevant_flags)
        rr = next((1.0 / rank for rank, flag in enumerate(relevant_flags, start=1) if flag), 0.0)

        recalls.append(1.0 if hit else 0.0)
        precisions.append(sum(relevant_flags) / len(results) if results else 0.0)
        reciprocal_ranks.append(rr)
        per_example.append(
            ExampleOutcome(
                query=example.query,
                hit=hit,
                reciprocal_rank=rr,
                top_result=(results[0].symbol_name or results[0].citation.doc_path) if results else None,
            )
        )

    n = len(examples)
    return RetrievalEvalReport(
        n_examples=n,
        k=k,
        recall_at_k=sum(recalls) / n if n else 0.0,
        precision_at_k=sum(precisions) / n if n else 0.0,
        mrr=sum(reciprocal_ranks) / n if n else 0.0,
        per_example=per_example,
    )


def run_full_eval(
    session: Session,
    *,
    k: int = DEFAULT_K,
    embedding_client: EmbeddingClient | None = None,
    connector: GitHubConnector | None = None,
    golden_set_path: pathlib.Path = DEFAULT_GOLDEN_SET_PATH,
) -> RetrievalEvalReport:
    """Ingests a fresh copy of the canonical fixture corpus, then evaluates
    hybrid search against it using the hand-labeled golden set."""
    embedding_client = embedding_client or EmbeddingClient()
    repo_url = build_fixture_repo()
    ingest_github_repo(session, repo_url=repo_url, embedding_client=embedding_client, connector=connector)
    examples = load_golden_set(golden_set_path)
    return evaluate_retrieval(session, examples, k=k, embedding_client=embedding_client)


def main() -> None:  # pragma: no cover - operational entrypoint
    import argparse

    from app.db.session import SessionLocal

    parser = argparse.ArgumentParser(
        description="Evaluate hybrid retrieval quality against docforge's hand-labeled golden set."
    )
    parser.add_argument("--k", type=int, default=DEFAULT_K)
    parser.add_argument("--golden-set", type=pathlib.Path, default=DEFAULT_GOLDEN_SET_PATH)
    args = parser.parse_args()

    with SessionLocal() as session:
        report = run_full_eval(session, k=args.k, golden_set_path=args.golden_set)

    print(f"n={report.n_examples} k={report.k}")
    print(f"recall@{report.k}={report.recall_at_k:.2f}")
    print(f"precision@{report.k}={report.precision_at_k:.2f}")
    print(f"mrr={report.mrr:.2f}")
    for outcome in report.per_example:
        status = "HIT " if outcome.hit else "MISS"
        print(f"  [{status}] {outcome.query!r} -> {outcome.top_result!r} (rr={outcome.reciprocal_rank:.2f})")


if __name__ == "__main__":  # pragma: no cover
    main()
