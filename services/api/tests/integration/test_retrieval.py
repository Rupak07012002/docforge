import pytest

from app.ingestion.pipeline import ingest_github_repo
from app.retrieval.schemas import SearchFilters
from app.retrieval.search import hybrid_search
from tests.integration.fakes import FakeEmbeddingClient


@pytest.fixture()
def ingested_repo(db_session, fixture_repo) -> FakeEmbeddingClient:
    embedding_client = FakeEmbeddingClient()
    ingest_github_repo(db_session, repo_url=fixture_repo, embedding_client=embedding_client)
    return embedding_client


def test_fulltext_match_surfaces_correct_chunk(db_session, ingested_repo):
    results = hybrid_search(db_session, query_text="add", embedding_client=ingested_repo, limit=5)

    add_result = next(r for r in results if r.symbol_name == "add")
    assert add_result.fulltext_rank is not None
    assert add_result.semantic_rank is not None
    assert add_result.score > 0


def test_citation_fields_are_populated(db_session, ingested_repo):
    results = hybrid_search(db_session, query_text="add", embedding_client=ingested_repo, limit=5)
    add_result = next(r for r in results if r.symbol_name == "add")

    assert add_result.citation.doc_path == "app.py"
    assert add_result.citation.symbol_name == "add"
    assert add_result.citation.start_line is not None
    assert add_result.citation.end_line is not None
    assert add_result.citation.locator.startswith("app.py#L")
    assert add_result.citation.source_uri  # points at the ingested repo


def test_doc_type_filter_excludes_other_types(db_session, ingested_repo):
    filters = SearchFilters(doc_type="markdown")
    results = hybrid_search(
        db_session, query_text="add", embedding_client=ingested_repo, filters=filters, limit=10
    )

    assert results  # "add" appears literally in README's Usage section too
    assert all(r.citation.doc_path == "README.md" for r in results)


def test_chunk_type_filter_excludes_classes(db_session, ingested_repo):
    filters = SearchFilters(chunk_type="function")
    results = hybrid_search(
        db_session, query_text="sub", embedding_client=ingested_repo, filters=filters, limit=10
    )

    assert results
    assert all(r.chunk_type == "function" for r in results)
    assert not any(r.symbol_name == "Calculator" for r in results)


def test_path_prefix_filter(db_session, ingested_repo):
    filters = SearchFilters(path_prefix="README")
    results = hybrid_search(
        db_session, query_text="usage", embedding_client=ingested_repo, filters=filters, limit=10
    )

    assert results
    assert all(r.citation.doc_path.startswith("README") for r in results)


def test_blank_query_returns_no_results(db_session, ingested_repo):
    results = hybrid_search(db_session, query_text="   ", embedding_client=ingested_repo, limit=5)
    assert results == []
