import json
import subprocess
from pathlib import Path
from uuid import UUID

from sqlalchemy import select

from app.agents.deps import AgentDeps
from app.agents.drift.graph import build_drift_graph
from app.agents.generate.graph import build_generate_graph
from app.agents.update.graph import build_update_graph
from app.ingestion.pipeline import ingest_github_repo
from app.models.citation_edge import CitationEdge
from app.models.doc import Doc
from app.models.doc_chunk import DocChunk
from app.models.review_task import ReviewTask
from tests.fakes import FakeLLMClient
from tests.integration.fakes import FakeEmbeddingClient


def test_generate_then_drift_then_update_on_a_fixture_repo(db_session, fixture_repo, node_session_factory):
    """Exercises the full agentic loop against a real (fixture) repo and a
    real Postgres, with only model calls mocked:

    ingest -> Generate drafts a cited doc -> the cited source changes ->
    DriftDetect flags the doc via its citation_edge -> UpdatePropose
    reconciles it into a new proposed doc, without touching the original.
    """
    embedding_client = FakeEmbeddingClient()

    # --- 1. Ingest -----------------------------------------------------
    ingest_result = ingest_github_repo(db_session, repo_url=fixture_repo, embedding_client=embedding_client)
    add_chunk = db_session.execute(select(DocChunk).where(DocChunk.symbol_name == "add")).scalar_one()
    original_add_content = add_chunk.content

    # --- 2. Generate: draft a doc citing `add` --------------------------
    outline = [
        {
            "title": "Arithmetic",
            "description": "covers the add function",
            "relevant_chunk_ids": [str(add_chunk.id)],
        }
    ]
    draft = {
        "content": "The `add` function returns the sum of its two arguments.",
        "claims": [{"text": "add returns the sum of its arguments", "cited_chunk_ids": [str(add_chunk.id)]}],
    }
    good_judge = {"faithfulness": 0.9, "coverage": 0.9, "clarity": 0.9, "rationale": "accurate"}
    generate_llm = FakeLLMClient(
        responses={
            "reasoning": [json.dumps(outline), "No concerns.", json.dumps(good_judge)],
            "draft": [json.dumps(draft)],
        }
    )
    generate_deps = AgentDeps(
        session_factory=node_session_factory, llm_client=generate_llm, embedding_client=embedding_client
    )
    generate_state = build_generate_graph(generate_deps).invoke(
        {
            "source_artifact_id": str(ingest_result.source_artifact_id),
            "topic": "Arithmetic",
            "target_path": "generated/arithmetic.md",
        }
    )
    assert generate_state["eval_result"]["passed"] is True
    generated_doc_id = generate_state["doc_id"]

    generated_doc = db_session.get(Doc, UUID(generated_doc_id))
    assert generated_doc.path == "generated/arithmetic.md"

    generated_chunk_ids = {
        row[0] for row in db_session.execute(select(DocChunk.id).where(DocChunk.doc_id == generated_doc.id)).all()
    }
    citation = db_session.execute(
        select(CitationEdge).where(CitationEdge.target_chunk_id == add_chunk.id)
    ).scalar_one()
    assert citation.source_chunk_id in generated_chunk_ids

    # --- 3. The cited source changes ------------------------------------
    repo_path = Path(fixture_repo.removeprefix("file://"))
    (repo_path / "app.py").write_text(
        "def add(a, b):\n"
        "    raise NotImplementedError('use add_v2 instead')\n"
        "\n\n"
        "class Calculator:\n"
        "    def sub(self, a, b):\n"
        "        return a - b\n"
    )
    subprocess.run(["git", "add", "-A"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "--quiet", "-m", "break add()"], cwd=repo_path, check=True, capture_output=True
    )
    ingest_github_repo(db_session, repo_url=fixture_repo, embedding_client=embedding_client)

    db_session.refresh(add_chunk)
    assert add_chunk.content != original_add_content  # same row, updated content_hash + content

    # --- 4. DriftDetect flags the generated doc -------------------------
    drift_llm = FakeLLMClient(
        responses={
            "classify": [
                json.dumps(
                    {"verdict": "major", "confidence": 0.95, "reason": "add() now always raises"}
                )
            ]
        }
    )
    drift_deps = AgentDeps(
        session_factory=node_session_factory, llm_client=drift_llm, embedding_client=embedding_client
    )
    drift_state = build_drift_graph(drift_deps).invoke({"changed_chunk_id": str(add_chunk.id)})

    assert len(drift_state["results"]) == 1
    drift_result = drift_state["results"][0]
    assert drift_result["flagged"] is True
    assert drift_result["doc_id"] == generated_doc_id

    drift_review_task = db_session.execute(
        select(ReviewTask).where(ReviewTask.task_type == "drift_flag")
    ).scalar_one()
    assert str(drift_review_task.doc_id) == generated_doc_id

    # --- 5. UpdatePropose reconciles it ----------------------------------
    reconciled = {
        "sections": [
            {
                "title": "Arithmetic",
                "content": "`add` is no longer implemented; use `add_v2` instead.",
                "claims": [
                    {"text": "add is no longer implemented", "cited_chunk_ids": [str(add_chunk.id)]}
                ],
            }
        ]
    }
    update_judge = {"faithfulness": 0.9, "coverage": 0.8, "clarity": 0.9, "rationale": "matches new source"}
    update_llm = FakeLLMClient(
        responses={"draft": [json.dumps(reconciled)], "reasoning": ["No concerns.", json.dumps(update_judge)]}
    )
    update_deps = AgentDeps(
        session_factory=node_session_factory, llm_client=update_llm, embedding_client=embedding_client
    )
    update_state = build_update_graph(update_deps).invoke(
        {"stale_doc_id": generated_doc_id, "new_source_chunk_id": str(add_chunk.id)}
    )

    assert update_state["eval_result"]["passed"] is True
    proposed_doc_id = update_state["doc_id"]
    assert proposed_doc_id != generated_doc_id

    proposed_doc = db_session.get(Doc, UUID(proposed_doc_id))
    assert proposed_doc.path == "proposed/generated/arithmetic.md"
    assert "no longer implemented" in proposed_doc.chunks[0].content

    # the original generated doc is untouched
    db_session.refresh(generated_doc)
    assert generated_doc.chunks[0].content == draft["content"]

    update_review_task = db_session.execute(
        select(ReviewTask).where(ReviewTask.task_type == "update_doc")
    ).scalar_one()
    assert str(update_review_task.doc_id) == proposed_doc_id
    assert update_review_task.payload["original_doc_id"] == generated_doc_id
