from __future__ import annotations

from uuid import UUID

from langgraph.types import Send

from app.agents.deps import AgentDeps
from app.agents.eval_gate import run_eval_gate
from app.agents.generate.state import GenerateState
from app.agents.json_utils import parse_json_response
from app.agents.persistence import persist_draft_doc
from app.agents.retrieval import retrieve_context
from app.agents.review import enqueue_review as enqueue_review_row
from app.agents.schemas import Claim, DraftSection
from app.agents.tracing import traced_node
from app.models.doc import Doc

PLAN_SYSTEM_PROMPT = """You are a technical writer planning a documentation page from source code and existing docs.
Respond with ONLY a JSON array (no markdown fences), 2-5 items:
[{"title": "<section title>", "description": "<what it should cover>", "relevant_chunk_ids": ["<chunk_id>", ...]}]
relevant_chunk_ids must be chosen from the chunk ids given to you."""

DRAFT_SYSTEM_PROMPT = """You are a technical writer drafting one section of a documentation page.
Every factual claim you make MUST cite the specific source chunk id(s) that support it. Never state
something the source material doesn't support - if you can't support a sentence, leave it out.
Respond with ONLY JSON (no markdown fences):
{"content": "<section markdown, 2-4 short paragraphs or a short list>",
 "claims": [{"text": "<claim>", "cited_chunk_ids": ["<chunk_id>", ...]}]}"""

CRITIQUE_SYSTEM_PROMPT = """You are reviewing a drafted documentation page for accuracy and completeness
against its source material. Be specific and brief (3 sentences max). If there are no concerns, say
"No concerns." """


def _format_context(chunks: list[dict]) -> str:
    return "\n\n".join(
        f"[{c['chunk_id']}] {c['doc_path']} ({c.get('symbol_name') or c['chunk_type']}):\n{c['content']}"
        for c in chunks
    )


def build_nodes(deps: AgentDeps) -> dict:
    @traced_node("fetch_source")
    def fetch_source(state: GenerateState) -> dict:
        with deps.session_factory() as session:
            context = retrieve_context(
                session,
                query_text=state["topic"],
                source_artifact_id=UUID(state["source_artifact_id"]),
                embedding_client=deps.embedding_client,
            )
        return {"source_context": context}

    @traced_node("plan_outline")
    def plan_outline(state: GenerateState) -> dict:
        messages = [
            {"role": "system", "content": PLAN_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"Topic: {state['topic']}\n\n"
                    f"Available source material:\n{_format_context(state['source_context'])}"
                ),
            },
        ]
        raw = deps.llm_client.complete("reasoning", messages)
        try:
            outline = parse_json_response(raw)
        except ValueError:
            outline = [
                {
                    "title": state["topic"],
                    "description": state["topic"],
                    "relevant_chunk_ids": [c["chunk_id"] for c in state["source_context"]],
                }
            ]
        return {"outline": outline}

    def route_to_sections(state: GenerateState) -> list[Send]:
        return [
            Send(
                "draft_one_section",
                {"section_plan": item, "source_context": state["source_context"]},
            )
            for item in state["outline"]
        ]

    @traced_node("draft_one_section")
    def draft_one_section(state: dict) -> dict:
        plan = state["section_plan"]
        all_context = state["source_context"]
        relevant_ids = set(plan.get("relevant_chunk_ids") or [])
        relevant_context = [c for c in all_context if c["chunk_id"] in relevant_ids] or all_context

        messages = [
            {"role": "system", "content": DRAFT_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"Section: {plan['title']} — {plan.get('description', '')}\n\n"
                    f"Relevant source material:\n{_format_context(relevant_context)}"
                ),
            },
        ]
        raw = deps.llm_client.complete("draft", messages)
        try:
            data = parse_json_response(raw)
            claims = [Claim(**c) for c in data.get("claims", [])]
            section = DraftSection(title=plan["title"], content=data["content"], claims=claims)
        except (ValueError, KeyError, TypeError):
            section = DraftSection(title=plan["title"], content=raw, claims=[])

        return {"sections": [section.model_dump()]}

    @traced_node("self_critique")
    def self_critique(state: GenerateState) -> dict:
        doc_text = "\n\n".join(f"## {s['title']}\n\n{s['content']}" for s in state["sections"])
        messages = [
            {"role": "system", "content": CRITIQUE_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"SOURCE MATERIAL:\n{_format_context(state['source_context'])}\n\n"
                    f"DRAFTED DOCUMENT:\n{doc_text}"
                ),
            },
        ]
        critique = deps.llm_client.complete("reasoning", messages)
        return {"critique": critique}

    @traced_node("attach_citations")
    def attach_citations(state: GenerateState) -> dict:
        sections = [DraftSection(**s) for s in state["sections"]]
        with deps.session_factory() as session:
            doc = persist_draft_doc(
                session,
                path=state["target_path"],
                title=state["topic"],
                doc_type="markdown",
                sections=sections,
            )
            doc_id = doc.id
        return {"doc_id": str(doc_id)}

    @traced_node("eval_gate")
    def eval_gate(state: GenerateState) -> dict:
        sections = [DraftSection(**s) for s in state["sections"]]
        with deps.session_factory() as session:
            doc = session.get(Doc, UUID(state["doc_id"]))
            assert doc is not None
            result = run_eval_gate(
                session,
                deps.llm_client,
                doc=doc,
                sections=sections,
                source_context=state["source_context"],
            )
        return {"eval_result": result.to_dict()}

    @traced_node("enqueue_review")
    def enqueue_review(state: GenerateState) -> dict:
        with deps.session_factory() as session:
            task = enqueue_review_row(
                session,
                task_type="generate_doc",
                doc_id=UUID(state["doc_id"]),
                source_artifact_id=UUID(state["source_artifact_id"]),
                payload={"topic": state["topic"], "target_path": state["target_path"]},
                result=state["eval_result"],
            )
        return {"review_task_id": str(task.id)}

    return {
        "fetch_source": fetch_source,
        "plan_outline": plan_outline,
        "route_to_sections": route_to_sections,
        "draft_one_section": draft_one_section,
        "self_critique": self_critique,
        "attach_citations": attach_citations,
        "eval_gate": eval_gate,
        "enqueue_review": enqueue_review,
    }
