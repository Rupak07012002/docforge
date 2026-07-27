from __future__ import annotations

import re
from urllib.parse import urlparse

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.agents.json_utils import parse_json_response
from app.agents.schemas import DeterministicCheckResult, DraftSection, EvalGateResult, EvalJudgeResult
from app.core.llm import LLMClient
from app.models.citation_edge import CitationEdge
from app.models.doc import Doc
from app.models.doc_chunk import DocChunk

THRESHOLDS = {"faithfulness": 0.7, "coverage": 0.7, "clarity": 0.7}

_MD_LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")

JUDGE_SYSTEM_PROMPT = """You are a strict documentation quality judge for an internal docs tool.
Score the DOCUMENT against the SOURCE MATERIAL on three dimensions, each 0.0-1.0:
- faithfulness: does every claim in the document actually match what the source material says? \
Penalize contradictions and unsupported specifics heavily.
- coverage: does the document cover the important things the source material describes?
- clarity: is the document well-organized and easy to follow for someone unfamiliar with the code?

Respond with ONLY a JSON object, no markdown fences, no commentary:
{"faithfulness": <float>, "coverage": <float>, "clarity": <float>, "rationale": "<1-2 sentences>"}
"""


def run_llm_judge(llm_client: LLMClient, *, doc_content: str, source_context: list[dict]) -> EvalJudgeResult:
    source_text = "\n\n".join(
        f"[{c['chunk_id']}] {c['doc_path']}:\n{c['content']}" for c in source_context
    )
    messages = [
        {"role": "system", "content": JUDGE_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": f"SOURCE MATERIAL:\n{source_text}\n\nDOCUMENT TO JUDGE:\n{doc_content}",
        },
    ]
    raw = llm_client.complete("reasoning", messages)
    try:
        data = parse_json_response(raw)
        return EvalJudgeResult.model_validate(data)
    except (ValueError, ValidationError):
        return EvalJudgeResult(
            faithfulness=0.0, coverage=0.0, clarity=0.0, rationale="judge output could not be parsed"
        )


def _extract_links(sections: list[DraftSection]) -> list[str]:
    text = "\n".join(s.content for s in sections)
    return _MD_LINK_RE.findall(text)


def _check_links(session: Session, sections: list[DraftSection]) -> list[str]:
    links = _extract_links(sections)
    if not links:
        return []

    known_paths = {row[0] for row in session.execute(select(Doc.path)).all()}
    broken: list[str] = []
    for link in links:
        parsed = urlparse(link)
        if parsed.scheme in ("http", "https"):
            if not parsed.netloc:
                broken.append(link)
            continue
        target = link.split("#", 1)[0].strip().lstrip("./")
        if target not in known_paths:
            broken.append(link)
    return broken


def run_deterministic_checks(session: Session, doc: Doc, sections: list[DraftSection]) -> DeterministicCheckResult:
    missing_citation_claims = [
        claim.text for section in sections for claim in section.claims if not claim.cited_chunk_ids
    ]

    chunks = session.execute(select(DocChunk).where(DocChunk.doc_id == doc.id)).scalars().all()
    chunk_ids = [c.id for c in chunks]
    edge_counts: dict = {}
    if chunk_ids:
        edge_counts = dict(
            session.execute(
                select(CitationEdge.source_chunk_id, func.count())
                .where(CitationEdge.source_chunk_id.in_(chunk_ids))
                .group_by(CitationEdge.source_chunk_id)
            ).all()
        )

    sections_claiming_citations = {s.title for s in sections if any(c.cited_chunk_ids for c in s.claims)}
    for chunk in chunks:
        if chunk.symbol_name in sections_claiming_citations and edge_counts.get(chunk.id, 0) == 0:
            missing_citation_claims.append(
                f"section '{chunk.symbol_name}' cited chunk ids that don't exist"
            )

    broken_links = _check_links(session, sections)

    return DeterministicCheckResult(
        citations_ok=not missing_citation_claims,
        links_ok=not broken_links,
        missing_citation_claims=missing_citation_claims,
        broken_links=broken_links,
    )


def combine_eval_gate_result(
    deterministic: DeterministicCheckResult, judge: EvalJudgeResult
) -> EvalGateResult:
    """Pure combination logic, split out from run_eval_gate so the
    pass/fail + failing-reasons behavior is unit-testable without a DB or a
    live model call."""
    failing_reasons: list[str] = []
    if not deterministic.citations_ok:
        failing_reasons.append(
            f"{len(deterministic.missing_citation_claims)} claim(s) missing citations: "
            + "; ".join(deterministic.missing_citation_claims[:5])
        )
    if not deterministic.links_ok:
        failing_reasons.append(f"broken links: {', '.join(deterministic.broken_links[:5])}")
    for dim, threshold in THRESHOLDS.items():
        score = getattr(judge, dim)
        if score < threshold:
            failing_reasons.append(f"{dim} {score:.2f} below threshold {threshold:.2f}")

    return EvalGateResult(
        passed=not failing_reasons,
        judge=judge,
        deterministic=deterministic,
        failing_reasons=failing_reasons,
    )


def run_eval_gate(
    session: Session,
    llm_client: LLMClient,
    *,
    doc: Doc,
    sections: list[DraftSection],
    source_context: list[dict],
) -> EvalGateResult:
    deterministic = run_deterministic_checks(session, doc, sections)
    doc_content = "\n\n".join(f"## {s.title}\n\n{s.content}" for s in sections)
    judge = run_llm_judge(llm_client, doc_content=doc_content, source_context=source_context)
    return combine_eval_gate_result(deterministic, judge)
