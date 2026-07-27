import json

from sqlalchemy import select

from app.agents.deps import AgentDeps
from app.agents.persistence import persist_draft_doc
from app.agents.schemas import Claim, DraftSection
from app.agents.update.graph import build_update_graph
from app.ingestion.pipeline import ingest_github_repo
from app.models.doc import Doc
from app.models.doc_chunk import DocChunk
from app.models.review_task import ReviewTask
from tests.fakes import FakeLLMClient
from tests.integration.fakes import FakeEmbeddingClient


def test_update_graph_creates_proposed_doc_without_touching_the_stale_one(
    db_session, fixture_repo, node_session_factory
):
    embedding_client = FakeEmbeddingClient()
    ingest_github_repo(db_session, repo_url=fixture_repo, embedding_client=embedding_client)
    add_chunk = db_session.execute(select(DocChunk).where(DocChunk.symbol_name == "add")).scalar_one()

    stale_doc = persist_draft_doc(
        db_session,
        path="generated/arithmetic.md",
        title="Arithmetic",
        doc_type="markdown",
        sections=[
            DraftSection(
                title="Arithmetic",
                content="add sums two numbers.",
                claims=[Claim(text="add sums two numbers", cited_chunk_ids=[str(add_chunk.id)])],
            )
        ],
    )
    stale_content_before = stale_doc.chunks[0].content

    reconciled = {
        "sections": [
            {
                "title": "Arithmetic",
                "content": "add sums two numbers and now logs the call.",
                "claims": [
                    {"text": "add sums two numbers and logs", "cited_chunk_ids": [str(add_chunk.id)]}
                ],
            }
        ]
    }
    judge = {"faithfulness": 0.9, "coverage": 0.85, "clarity": 0.9, "rationale": "reconciled correctly"}
    fake_llm = FakeLLMClient(
        responses={"draft": [json.dumps(reconciled)], "reasoning": ["No concerns.", json.dumps(judge)]}
    )
    deps = AgentDeps(
        session_factory=node_session_factory, llm_client=fake_llm, embedding_client=embedding_client
    )
    graph = build_update_graph(deps)

    final_state = graph.invoke(
        {"stale_doc_id": str(stale_doc.id), "new_source_chunk_id": str(add_chunk.id)}
    )

    assert final_state["eval_result"]["passed"] is True

    proposed_doc = db_session.execute(
        select(Doc).where(Doc.path == "proposed/generated/arithmetic.md")
    ).scalar_one()
    assert proposed_doc.id != stale_doc.id
    assert "logs the call" in proposed_doc.chunks[0].content

    # the original stays exactly as it was
    db_session.refresh(stale_doc)
    assert stale_doc.chunks[0].content == stale_content_before

    review_tasks = (
        db_session.execute(select(ReviewTask).where(ReviewTask.task_type == "update_doc")).scalars().all()
    )
    assert len(review_tasks) == 1
    assert review_tasks[0].doc_id == proposed_doc.id
    assert review_tasks[0].payload["original_doc_id"] == str(stale_doc.id)
