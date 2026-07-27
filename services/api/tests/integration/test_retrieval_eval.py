from app.evaluation.retrieval_eval import load_golden_set, run_full_eval
from tests.integration.fakes import FakeEmbeddingClient


def test_retrieval_eval_meets_quality_bar_on_golden_set(db_session):
    embedding_client = FakeEmbeddingClient()

    report = run_full_eval(db_session, k=5, embedding_client=embedding_client)

    assert report.n_examples == len(load_golden_set())
    # The golden set's queries are keyword-literal by design (see
    # eval/retrieval_golden_set.json), so full-text search alone should
    # carry these regardless of embedding quality — semantic search here
    # uses deterministic *fake* vectors (no live LiteLLM gateway in tests),
    # so this bar checks the fusion/filter pipeline, not real embedding
    # quality. Run `just eval` against a real corpus for that.
    assert report.recall_at_k >= 0.85, report.per_example
    assert report.mrr >= 0.7, report.per_example


def test_retrieval_eval_reports_a_result_for_every_example(db_session):
    embedding_client = FakeEmbeddingClient()

    report = run_full_eval(db_session, k=5, embedding_client=embedding_client)

    assert len(report.per_example) == report.n_examples
    assert all(outcome.top_result is not None for outcome in report.per_example)
