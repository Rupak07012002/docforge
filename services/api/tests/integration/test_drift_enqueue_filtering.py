from app.models.citation_edge import CitationEdge
from app.models.doc import Doc
from app.models.doc_chunk import DocChunk
from app.models.source_artifact import SourceArtifact
from app.worker import tasks as tasks_module


def _make_chunk(session, *, source_artifact, path, symbol_name, content):
    doc = Doc(
        source_artifact_id=source_artifact.id,
        path=path,
        doc_type="code",
        language="python",
        title=path,
        content_hash="deadbeef",
    )
    session.add(doc)
    session.flush()
    chunk = DocChunk(
        doc_id=doc.id,
        chunk_index=0,
        symbol_name=symbol_name,
        chunk_type="function",
        content=content,
        content_hash="deadbeef",
    )
    session.add(chunk)
    session.flush()
    return doc, chunk


def test_enqueue_drift_checks_only_targets_cited_chunks(db_session, monkeypatch):
    source_artifact = SourceArtifact(
        source_type="github", external_id="acme/widgets", uri="https://github.com/acme/widgets.git"
    )
    db_session.add(source_artifact)
    db_session.flush()

    _cited_doc, cited_source_chunk = _make_chunk(
        db_session,
        source_artifact=source_artifact,
        path="lib_cited.py",
        symbol_name="cited_fn",
        content="def cited_fn(): ...",
    )
    _uncited_doc, uncited_source_chunk = _make_chunk(
        db_session,
        source_artifact=source_artifact,
        path="lib_uncited.py",
        symbol_name="uncited_fn",
        content="def uncited_fn(): ...",
    )
    _citing_doc, citing_chunk = _make_chunk(
        db_session,
        source_artifact=source_artifact,
        path="README.md",
        symbol_name="Overview",
        content="See cited_fn.",
    )

    db_session.add(
        CitationEdge(
            source_chunk_id=citing_chunk.id, target_chunk_id=cited_source_chunk.id, edge_type="cites"
        )
    )
    db_session.commit()

    enqueued_calls: list[str] = []
    monkeypatch.setattr(
        tasks_module.run_drift_detect_task,
        "delay",
        lambda changed_chunk_id: enqueued_calls.append(changed_chunk_id),
    )

    enqueued = tasks_module._enqueue_drift_checks(
        db_session, [str(cited_source_chunk.id), str(uncited_source_chunk.id)]
    )

    assert enqueued == [str(cited_source_chunk.id)]
    assert enqueued_calls == [str(cited_source_chunk.id)]


def test_enqueue_drift_checks_returns_empty_for_no_citers(db_session, monkeypatch):
    source_artifact = SourceArtifact(
        source_type="github", external_id="acme/widgets2", uri="https://github.com/acme/widgets2.git"
    )
    db_session.add(source_artifact)
    db_session.flush()

    _doc, chunk = _make_chunk(
        db_session,
        source_artifact=source_artifact,
        path="lonely.py",
        symbol_name="lonely_fn",
        content="def lonely_fn(): ...",
    )
    db_session.commit()

    monkeypatch.setattr(
        tasks_module.run_drift_detect_task,
        "delay",
        lambda changed_chunk_id: _fail_if_called(),  # pragma: no cover
    )

    enqueued = tasks_module._enqueue_drift_checks(db_session, [str(chunk.id)])

    assert enqueued == []


def _fail_if_called():
    raise AssertionError("run_drift_detect_task.delay should not have been called")
