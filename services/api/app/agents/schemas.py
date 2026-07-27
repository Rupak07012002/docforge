from __future__ import annotations

from dataclasses import dataclass, field

from pydantic import BaseModel, Field


class Claim(BaseModel):
    """One assertion made in a drafted section, and the source chunks (by
    id, as strings) that ground it. An empty cited_chunk_ids means the
    claim is unsupported — the eval gate rejects those."""

    text: str
    cited_chunk_ids: list[str] = Field(default_factory=list)


class DraftSection(BaseModel):
    title: str
    content: str  # rendered markdown for this section
    claims: list[Claim] = Field(default_factory=list)

    @property
    def cited_chunk_ids(self) -> list[str]:
        seen: list[str] = []
        for claim in self.claims:
            for chunk_id in claim.cited_chunk_ids:
                if chunk_id not in seen:
                    seen.append(chunk_id)
        return seen


class EvalJudgeResult(BaseModel):
    faithfulness: float
    coverage: float
    clarity: float
    rationale: str


@dataclass(frozen=True)
class DeterministicCheckResult:
    citations_ok: bool
    links_ok: bool
    missing_citation_claims: list[str] = field(default_factory=list)
    broken_links: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class EvalGateResult:
    passed: bool
    judge: EvalJudgeResult
    deterministic: DeterministicCheckResult
    failing_reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "passed": self.passed,
            "faithfulness": self.judge.faithfulness,
            "coverage": self.judge.coverage,
            "clarity": self.judge.clarity,
            "rationale": self.judge.rationale,
            "citations_ok": self.deterministic.citations_ok,
            "links_ok": self.deterministic.links_ok,
            "missing_citation_claims": self.deterministic.missing_citation_claims,
            "broken_links": self.deterministic.broken_links,
            "failing_reasons": self.failing_reasons,
        }
