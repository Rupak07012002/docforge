from __future__ import annotations

from uuid import UUID

from langgraph.types import Send
from sqlalchemy import select

from app.agents.deps import AgentDeps
from app.agents.drift.classifier import classify_drift
from app.agents.drift.state import DriftState
from app.agents.review import enqueue_review as enqueue_review_row
from app.agents.tracing import traced_node
from app.models.citation_edge import CitationEdge
from app.models.doc import Doc
from app.models.doc_chunk import DocChunk

# "none" -> 0.0, "minor" -> 0.5, "major" -> 1.0
_VERDICT_SCORE = {"none": 0.0, "minor": 0.5, "major": 1.0}
FLAG_THRESHOLD = 0.5


def _chunk_to_dict(chunk: DocChunk, doc: Doc) -> dict:
    return {
        "chunk_id": str(chunk.id),
        "doc_id": str(doc.id),
        "doc_path": doc.path,
        "symbol_name": chunk.symbol_name,
        "content": chunk.content,
    }


def build_nodes(deps: AgentDeps) -> dict:
    @traced_node("load_changed_source")
    def load_changed_source(state: DriftState) -> dict:
        with deps.session_factory() as session:
            chunk = session.get(DocChunk, UUID(state["changed_chunk_id"]))
            assert chunk is not None
            doc = session.get(Doc, chunk.doc_id)
            assert doc is not None
            return {"changed_chunk": _chunk_to_dict(chunk, doc)}

    @traced_node("find_citing_docs")
    def find_citing_docs(state: DriftState) -> dict:
        with deps.session_factory() as session:
            stmt = (
                select(DocChunk, Doc)
                .join(Doc, DocChunk.doc_id == Doc.id)
                .join(CitationEdge, CitationEdge.source_chunk_id == DocChunk.id)
                .where(CitationEdge.target_chunk_id == UUID(state["changed_chunk_id"]))
            )
            rows = session.execute(stmt).all()
            citing = [_chunk_to_dict(chunk, doc) for chunk, doc in rows]
        return {"citing_chunks": citing}

    def route_to_assessments(state: DriftState) -> list[Send]:
        return [
            Send("assess_drift", {"citing_chunk": c, "changed_chunk": state["changed_chunk"]})
            for c in state["citing_chunks"]
        ]

    @traced_node("assess_drift")
    def assess_drift(state: dict) -> dict:
        changed_chunk = state["changed_chunk"]
        citing_chunk = state["citing_chunk"]

        result = classify_drift(
            deps.llm_client,
            source_content=changed_chunk["content"],
            doc_content=citing_chunk["content"],
            doc_path=citing_chunk["doc_path"],
        )

        return {
            "changed_chunk": changed_chunk,
            "citing_chunk": citing_chunk,
            "verdict": result["verdict"],
            "confidence": result["confidence"],
            "reason": result["reason"],
            "escalated": result["escalated"],
            "model_used": result["model_used"],
        }

    @traced_node("score")
    def score(state: dict) -> dict:
        drift_score = _VERDICT_SCORE.get(state["verdict"], 1.0)
        return {"drift_score": drift_score}

    @traced_node("flag_or_pass")
    def flag_or_pass(state: dict) -> dict:
        flagged = state["drift_score"] >= FLAG_THRESHOLD
        citing_chunk = state["citing_chunk"]
        changed_chunk = state["changed_chunk"]

        review_task_id = None
        if flagged:
            with deps.session_factory() as session:
                task = enqueue_review_row(
                    session,
                    task_type="drift_flag",
                    doc_id=UUID(citing_chunk["doc_id"]),
                    payload={
                        "changed_chunk_id": changed_chunk["chunk_id"],
                        "citing_chunk_id": citing_chunk["chunk_id"],
                    },
                    result={
                        "verdict": state["verdict"],
                        "confidence": state["confidence"],
                        "reason": state["reason"],
                        "drift_score": state["drift_score"],
                        "escalated": state["escalated"],
                        "model_used": state["model_used"],
                    },
                )
                review_task_id = str(task.id)

        return {
            "results": [
                {
                    "doc_id": citing_chunk["doc_id"],
                    "doc_path": citing_chunk["doc_path"],
                    "chunk_id": citing_chunk["chunk_id"],
                    "verdict": state["verdict"],
                    "confidence": state["confidence"],
                    "drift_score": state["drift_score"],
                    "escalated": state["escalated"],
                    "model_used": state["model_used"],
                    "flagged": flagged,
                    "review_task_id": review_task_id,
                }
            ]
        }

    return {
        "load_changed_source": load_changed_source,
        "find_citing_docs": find_citing_docs,
        "route_to_assessments": route_to_assessments,
        "assess_drift": assess_drift,
        "score": score,
        "flag_or_pass": flag_or_pass,
    }
