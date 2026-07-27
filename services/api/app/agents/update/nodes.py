from __future__ import annotations

from uuid import UUID

from sqlalchemy import select

from app.agents.deps import AgentDeps
from app.agents.eval_gate import run_eval_gate
from app.agents.json_utils import parse_json_response
from app.agents.persistence import persist_draft_doc
from app.agents.review import enqueue_review as enqueue_review_row
from app.agents.schemas import Claim, DraftSection
from app.agents.tracing import traced_node
from app.agents.update.state import UpdateState
from app.models.citation_edge import CitationEdge
from app.models.doc import Doc
from app.models.doc_chunk import DocChunk

RECONCILE_SYSTEM_PROMPT = """You are reconciling existing documentation with source code that changed since
it was written. You'll be given the EXISTING SECTIONS (each with what it currently cites) and the UPDATED
SOURCE. Revise only the sections that are now inaccurate given the updated source; carry forward sections
that are still accurate as-is, keeping their original citations. Every claim must cite the specific chunk
id(s) (existing or the updated source's) that support it - never state something the source doesn't support.
Respond with ONLY JSON (no markdown fences), covering ALL sections (revised and unchanged):
{"sections": [{"title": "<title>", "content": "<markdown>",
  "claims": [{"text": "<claim>", "cited_chunk_ids": ["<chunk_id>", ...]}]}]}"""

CRITIQUE_SYSTEM_PROMPT = """You are reviewing a reconciled documentation page for accuracy against its
source material, focusing especially on whether it correctly reflects the UPDATED source. Be specific and
brief (3 sentences max). If there are no concerns, say "No concerns." """


def _format_chunk(chunk_id: str, doc_path: str, symbol: str | None, content: str) -> str:
    return f"[{chunk_id}] {doc_path} ({symbol or 'section'}):\n{content}"


def build_nodes(deps: AgentDeps) -> dict:
    @traced_node("load_stale_doc_and_new_source")
    def load_stale_doc_and_new_source(state: UpdateState) -> dict:
        with deps.session_factory() as session:
            doc = session.get(Doc, UUID(state["stale_doc_id"]))
            assert doc is not None
            chunks = (
                session.execute(
                    select(DocChunk).where(DocChunk.doc_id == doc.id).order_by(DocChunk.chunk_index)
                )
                .scalars()
                .all()
            )
            sections = []
            for chunk in chunks:
                cited = (
                    session.execute(
                        select(CitationEdge.target_chunk_id).where(
                            CitationEdge.source_chunk_id == chunk.id
                        )
                    )
                    .scalars()
                    .all()
                )
                sections.append(
                    {
                        "chunk_id": str(chunk.id),
                        "title": chunk.symbol_name or f"Section {chunk.chunk_index}",
                        "content": chunk.content,
                        "cited_chunk_ids": [str(c) for c in cited],
                    }
                )

            new_chunk = session.get(DocChunk, UUID(state["new_source_chunk_id"]))
            assert new_chunk is not None
            new_doc = session.get(Doc, new_chunk.doc_id)
            assert new_doc is not None

            return {
                "stale_doc": {"doc_id": str(doc.id), "path": doc.path, "title": doc.title, "sections": sections},
                "new_source": {
                    "chunk_id": str(new_chunk.id),
                    "doc_path": new_doc.path,
                    "symbol_name": new_chunk.symbol_name,
                    "content": new_chunk.content,
                },
            }

    @traced_node("draft_reconciled_diff")
    def draft_reconciled_diff(state: UpdateState) -> dict:
        stale_doc = state["stale_doc"]
        new_source = state["new_source"]

        existing_text = "\n\n".join(
            _format_chunk(s["chunk_id"], stale_doc["path"], s["title"], s["content"])
            + f"\n(currently cites: {', '.join(s['cited_chunk_ids']) or 'nothing'})"
            for s in stale_doc["sections"]
        )
        new_source_text = _format_chunk(
            new_source["chunk_id"], new_source["doc_path"], new_source["symbol_name"], new_source["content"]
        )

        messages = [
            {"role": "system", "content": RECONCILE_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": f"EXISTING SECTIONS:\n{existing_text}\n\nUPDATED SOURCE:\n{new_source_text}",
            },
        ]
        raw = deps.llm_client.complete("draft", messages)
        try:
            data = parse_json_response(raw)
            sections = [
                DraftSection(
                    title=s["title"],
                    content=s["content"],
                    claims=[Claim(**c) for c in s.get("claims", [])],
                )
                for s in data["sections"]
            ]
        except (ValueError, KeyError, TypeError):
            sections = [
                DraftSection(title=s["title"], content=s["content"], claims=[])
                for s in stale_doc["sections"]
            ]

        with deps.session_factory() as session:
            doc = persist_draft_doc(
                session,
                path=f"proposed/{stale_doc['path']}",
                title=stale_doc["title"],
                doc_type="markdown",
                sections=sections,
            )
            doc_id = doc.id

        return {
            "sections": [s.model_dump() for s in sections],
            "doc_id": str(doc_id),
            "original_doc_id": stale_doc["doc_id"],
        }

    @traced_node("self_critique")
    def self_critique(state: UpdateState) -> dict:
        doc_text = "\n\n".join(f"## {s['title']}\n\n{s['content']}" for s in state["sections"])
        new_source = state["new_source"]
        messages = [
            {"role": "system", "content": CRITIQUE_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"UPDATED SOURCE:\n{_format_chunk(new_source['chunk_id'], new_source['doc_path'], new_source['symbol_name'], new_source['content'])}\n\n"
                    f"RECONCILED DOCUMENT:\n{doc_text}"
                ),
            },
        ]
        critique = deps.llm_client.complete("reasoning", messages)
        return {"critique": critique}

    @traced_node("eval_gate")
    def eval_gate(state: UpdateState) -> dict:
        sections = [DraftSection(**s) for s in state["sections"]]
        with deps.session_factory() as session:
            doc = session.get(Doc, UUID(state["doc_id"]))
            assert doc is not None
            result = run_eval_gate(
                session,
                deps.llm_client,
                doc=doc,
                sections=sections,
                source_context=[state["new_source"]],
            )
        return {"eval_result": result.to_dict()}

    @traced_node("enqueue_review")
    def enqueue_review(state: UpdateState) -> dict:
        with deps.session_factory() as session:
            task = enqueue_review_row(
                session,
                task_type="update_doc",
                doc_id=UUID(state["doc_id"]),
                payload={
                    "original_doc_id": state["original_doc_id"],
                    "new_source_chunk_id": state["new_source_chunk_id"],
                },
                result=state["eval_result"],
            )
        return {"review_task_id": str(task.id)}

    return {
        "load_stale_doc_and_new_source": load_stale_doc_and_new_source,
        "draft_reconciled_diff": draft_reconciled_diff,
        "self_critique": self_critique,
        "eval_gate": eval_gate,
        "enqueue_review": enqueue_review,
    }
