import json

from sqlalchemy import select

from app.agents.deps import AgentDeps
from app.agents.generate.graph import build_generate_graph
from app.ingestion.pipeline import ingest_github_repo
from app.models.citation_edge import CitationEdge
from app.models.doc import Doc
from app.models.doc_chunk import DocChunk
from app.models.review_task import ReviewTask
from tests.fakes import FakeLLMClient
from tests.integration.fakes import FakeEmbeddingClient


def test_generate_graph_persists_doc_with_citations_and_passes_eval(
    db_session, fixture_repo, node_session_factory
):
    embedding_client = FakeEmbeddingClient()
    ingest_result = ingest_github_repo(db_session, repo_url=fixture_repo, embedding_client=embedding_client)

    add_chunk = db_session.execute(select(DocChunk).where(DocChunk.symbol_name == "add")).scalar_one()

    outline = [
        {
            "title": "Arithmetic",
            "description": "covers the add function",
            "relevant_chunk_ids": [str(add_chunk.id)],
        }
    ]
    draft = {
        "content": "The `add` function sums two numbers.",
        "claims": [{"text": "add sums two numbers", "cited_chunk_ids": [str(add_chunk.id)]}],
    }
    judge = {"faithfulness": 0.9, "coverage": 0.9, "clarity": 0.9, "rationale": "accurate and clear"}
    fake_llm = FakeLLMClient(
        responses={
            "reasoning": [json.dumps(outline), "No concerns.", json.dumps(judge)],
            "draft": [json.dumps(draft)],
        }
    )

    deps = AgentDeps(
        session_factory=node_session_factory, llm_client=fake_llm, embedding_client=embedding_client
    )
    graph = build_generate_graph(deps)

    final_state = graph.invoke(
        {
            "source_artifact_id": str(ingest_result.source_artifact_id),
            "topic": "Arithmetic",
            "target_path": "generated/arithmetic.md",
        }
    )

    assert final_state["eval_result"]["passed"] is True

    doc = db_session.execute(select(Doc).where(Doc.path == "generated/arithmetic.md")).scalar_one()
    assert doc.source_artifact.source_type == "generated"

    chunks = db_session.execute(select(DocChunk).where(DocChunk.doc_id == doc.id)).scalars().all()
    assert len(chunks) == 1
    assert chunks[0].symbol_name == "Arithmetic"

    edges = (
        db_session.execute(select(CitationEdge).where(CitationEdge.source_chunk_id == chunks[0].id))
        .scalars()
        .all()
    )
    assert len(edges) == 1
    assert edges[0].target_chunk_id == add_chunk.id
    assert edges[0].edge_type == "cites"

    review_tasks = (
        db_session.execute(select(ReviewTask).where(ReviewTask.task_type == "generate_doc")).scalars().all()
    )
    assert len(review_tasks) == 1
    assert review_tasks[0].doc_id == doc.id
    assert review_tasks[0].result["passed"] is True


def test_generate_graph_still_enqueues_review_when_eval_fails(
    db_session, fixture_repo, node_session_factory
):
    embedding_client = FakeEmbeddingClient()
    ingest_result = ingest_github_repo(db_session, repo_url=fixture_repo, embedding_client=embedding_client)

    outline = [{"title": "Unsupported", "description": "no real citation", "relevant_chunk_ids": []}]
    draft = {
        "content": "This function does something magical.",
        "claims": [{"text": "it's magical", "cited_chunk_ids": []}],  # no citation -> deterministic fail
    }
    judge = {"faithfulness": 0.2, "coverage": 0.9, "clarity": 0.9, "rationale": "unsupported claim"}
    fake_llm = FakeLLMClient(
        responses={
            "reasoning": [json.dumps(outline), "Missing citations.", json.dumps(judge)],
            "draft": [json.dumps(draft)],
        }
    )

    deps = AgentDeps(
        session_factory=node_session_factory, llm_client=fake_llm, embedding_client=embedding_client
    )
    graph = build_generate_graph(deps)

    final_state = graph.invoke(
        {
            "source_artifact_id": str(ingest_result.source_artifact_id),
            "topic": "Unsupported",
            "target_path": "generated/unsupported.md",
        }
    )

    assert final_state["eval_result"]["passed"] is False
    assert final_state["eval_result"]["citations_ok"] is False
    assert final_state["eval_result"]["failing_reasons"]  # non-empty

    review_tasks = (
        db_session.execute(select(ReviewTask).where(ReviewTask.task_type == "generate_doc")).scalars().all()
    )
    assert len(review_tasks) == 1
    assert review_tasks[0].result["passed"] is False
    assert review_tasks[0].status.value == "succeeded"  # the graph ran fine; the *content* failed eval
