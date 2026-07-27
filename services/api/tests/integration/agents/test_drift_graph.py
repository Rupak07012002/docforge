import json

from sqlalchemy import select

from app.agents.deps import AgentDeps
from app.agents.drift.graph import build_drift_graph
from app.agents.persistence import persist_draft_doc
from app.agents.schemas import Claim, DraftSection
from app.ingestion.pipeline import ingest_github_repo
from app.models.doc_chunk import DocChunk
from app.models.review_task import ReviewTask
from tests.fakes import FakeLLMClient
from tests.integration.fakes import FakeEmbeddingClient


def _citing_doc(db_session, add_chunk_id):
    return persist_draft_doc(
        db_session,
        path="generated/arithmetic.md",
        title="Arithmetic",
        doc_type="markdown",
        sections=[
            DraftSection(
                title="Arithmetic",
                content="The add function returns the sum of two numbers.",
                claims=[Claim(text="add returns the sum", cited_chunk_ids=[str(add_chunk_id)])],
            )
        ],
    )


def test_drift_graph_flags_citing_doc_when_source_no_longer_matches(
    db_session, fixture_repo, node_session_factory
):
    embedding_client = FakeEmbeddingClient()
    ingest_github_repo(db_session, repo_url=fixture_repo, embedding_client=embedding_client)
    add_chunk = db_session.execute(select(DocChunk).where(DocChunk.symbol_name == "add")).scalar_one()
    citing_doc = _citing_doc(db_session, add_chunk.id)

    fake_llm = FakeLLMClient(
        responses={
            "classify": [
                json.dumps({"verdict": "major", "confidence": 0.95, "reason": "add now multiplies"})
            ]
        }
    )
    deps = AgentDeps(
        session_factory=node_session_factory, llm_client=fake_llm, embedding_client=embedding_client
    )
    graph = build_drift_graph(deps)

    final_state = graph.invoke({"changed_chunk_id": str(add_chunk.id)})

    assert len(final_state["results"]) == 1
    result = final_state["results"][0]
    assert result["flagged"] is True
    assert result["verdict"] == "major"
    assert result["escalated"] is False  # confidence 0.95 cleared the bar, no Opus call needed

    review_tasks = (
        db_session.execute(select(ReviewTask).where(ReviewTask.task_type == "drift_flag")).scalars().all()
    )
    assert len(review_tasks) == 1
    assert review_tasks[0].doc_id == citing_doc.id
    assert review_tasks[0].result["verdict"] == "major"


def test_drift_graph_does_not_flag_when_doc_still_matches_source(
    db_session, fixture_repo, node_session_factory
):
    embedding_client = FakeEmbeddingClient()
    ingest_github_repo(db_session, repo_url=fixture_repo, embedding_client=embedding_client)
    add_chunk = db_session.execute(select(DocChunk).where(DocChunk.symbol_name == "add")).scalar_one()
    _citing_doc(db_session, add_chunk.id)

    fake_llm = FakeLLMClient(
        responses={"classify": [json.dumps({"verdict": "none", "confidence": 0.9, "reason": "still matches"})]}
    )
    deps = AgentDeps(
        session_factory=node_session_factory, llm_client=fake_llm, embedding_client=embedding_client
    )
    graph = build_drift_graph(deps)

    final_state = graph.invoke({"changed_chunk_id": str(add_chunk.id)})

    assert final_state["results"][0]["flagged"] is False
    review_tasks = (
        db_session.execute(select(ReviewTask).where(ReviewTask.task_type == "drift_flag")).scalars().all()
    )
    assert review_tasks == []
