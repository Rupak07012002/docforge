import subprocess
from pathlib import Path

from sqlalchemy import select

from app.ingestion.pipeline import ingest_github_repo
from app.models.doc import Doc
from app.models.doc_chunk import DocChunk
from app.models.source_artifact import SourceArtifact
from tests.integration.fakes import FakeEmbeddingClient


def test_ingest_creates_source_artifact_docs_and_chunks(db_session, fixture_repo):
    embedding_client = FakeEmbeddingClient()

    result = ingest_github_repo(db_session, repo_url=fixture_repo, embedding_client=embedding_client)

    assert result.docs_seen == 2
    assert result.docs_changed == 2
    assert result.chunks_embedded > 0
    assert len(embedding_client.calls) > 0

    source_artifacts = db_session.execute(select(SourceArtifact)).scalars().all()
    assert len(source_artifacts) == 1
    assert source_artifacts[0].source_type == "github"
    assert source_artifacts[0].last_ingested_at is not None

    docs = db_session.execute(select(Doc)).scalars().all()
    assert {d.path for d in docs} == {"app.py", "README.md"}

    chunks = db_session.execute(select(DocChunk)).scalars().all()
    symbol_names = {c.symbol_name for c in chunks}
    assert {"add", "Calculator", "sub"} <= symbol_names
    assert all(c.embedding is not None for c in chunks)


def test_ingest_is_idempotent_when_nothing_changed(db_session, fixture_repo):
    embedding_client = FakeEmbeddingClient()

    ingest_github_repo(db_session, repo_url=fixture_repo, embedding_client=embedding_client)
    chunks_after_first = {
        c.id: c.content_hash
        for c in db_session.execute(select(DocChunk)).scalars().all()
    }
    calls_after_first = len(embedding_client.calls)

    result = ingest_github_repo(db_session, repo_url=fixture_repo, embedding_client=embedding_client)

    assert result.docs_changed == 0
    assert result.chunks_embedded == 0
    assert len(embedding_client.calls) == calls_after_first  # no new embedding calls

    chunks_after_second = {
        c.id: c.content_hash
        for c in db_session.execute(select(DocChunk)).scalars().all()
    }
    assert chunks_after_second == chunks_after_first  # same rows, untouched

    source_artifacts = db_session.execute(select(SourceArtifact)).scalars().all()
    assert len(source_artifacts) == 1  # upserted, not duplicated


def test_ingest_only_reembeds_the_chunk_that_actually_changed(db_session, fixture_repo):
    embedding_client = FakeEmbeddingClient()
    ingest_github_repo(db_session, repo_url=fixture_repo, embedding_client=embedding_client)
    calls_after_first = len(embedding_client.calls)

    repo_path = Path(fixture_repo.removeprefix("file://"))
    (repo_path / "app.py").write_text(
        "def add(a, b):\n"
        "    return a + b + 1\n"  # only this function's body changes
        "\n\n"
        "class Calculator:\n"
        "    def sub(self, a, b):\n"
        "        return a - b\n"
    )
    subprocess.run(["git", "add", "-A"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "--quiet", "-m", "tweak add()"], cwd=repo_path, check=True, capture_output=True
    )

    result = ingest_github_repo(db_session, repo_url=fixture_repo, embedding_client=embedding_client)

    assert result.docs_changed == 1  # only app.py changed, README.md untouched
    assert result.chunks_embedded == 1  # only the `add` chunk's content changed
    assert len(embedding_client.calls) == calls_after_first + 1

    add_chunk = db_session.execute(
        select(DocChunk).where(DocChunk.symbol_name == "add")
    ).scalar_one()
    assert "+ 1" in add_chunk.content


def test_ingest_removes_chunks_for_deleted_symbols(db_session, fixture_repo):
    embedding_client = FakeEmbeddingClient()
    ingest_github_repo(db_session, repo_url=fixture_repo, embedding_client=embedding_client)

    repo_path = Path(fixture_repo.removeprefix("file://"))
    (repo_path / "app.py").write_text("def add(a, b):\n    return a + b\n")
    subprocess.run(["git", "add", "-A"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "--quiet", "-m", "remove Calculator"], cwd=repo_path, check=True, capture_output=True
    )

    ingest_github_repo(db_session, repo_url=fixture_repo, embedding_client=embedding_client)

    doc = db_session.execute(select(Doc).where(Doc.path == "app.py")).scalar_one()
    remaining_chunks = db_session.execute(
        select(DocChunk).where(DocChunk.doc_id == doc.id)
    ).scalars().all()
    assert {c.symbol_name for c in remaining_chunks} == {"add"}
