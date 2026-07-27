from app.agents.schemas import Claim, DraftSection


def test_cited_chunk_ids_dedups_across_claims_preserving_order():
    section = DraftSection(
        title="Payments",
        content="...",
        claims=[
            Claim(text="claim a", cited_chunk_ids=["c1", "c2"]),
            Claim(text="claim b", cited_chunk_ids=["c2", "c3"]),
        ],
    )

    assert section.cited_chunk_ids == ["c1", "c2", "c3"]


def test_cited_chunk_ids_empty_when_no_claims_cite_anything():
    section = DraftSection(title="Payments", content="...", claims=[Claim(text="unsupported")])
    assert section.cited_chunk_ids == []
