from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

import app.ingestion.pipeline as pipeline_module
from app.models.review_task import ReviewTask, ReviewTaskStatus
from app.worker import tasks as tasks_module
from tests.integration.fakes import FakeEmbeddingClient


def test_ingest_task_records_a_succeeded_review_task(db_session, fixture_repo, monkeypatch, engine):
    test_session_local = sessionmaker(bind=engine, future=True, expire_on_commit=False)
    monkeypatch.setattr(tasks_module, "SessionLocal", test_session_local)
    monkeypatch.setattr(pipeline_module, "EmbeddingClient", lambda *a, **kw: FakeEmbeddingClient())

    async_result = tasks_module.ingest_github_repo_task.apply(kwargs={"repo_url": fixture_repo})

    assert async_result.successful()
    result_payload = async_result.result
    assert result_payload["docs_seen"] == 2

    review_tasks = db_session.execute(select(ReviewTask)).scalars().all()
    assert len(review_tasks) == 1
    review_task = review_tasks[0]
    assert review_task.status == ReviewTaskStatus.SUCCEEDED
    assert review_task.task_type == "ingest_github_repo"
    assert review_task.celery_task_id == async_result.id
    assert review_task.payload == {"repo_url": fixture_repo, "ref": "HEAD"}
    assert review_task.result["docs_seen"] == 2
    assert review_task.started_at is not None
    assert review_task.completed_at is not None


def test_ingest_task_records_a_failed_review_task_on_error(db_session, monkeypatch, engine):
    test_session_local = sessionmaker(bind=engine, future=True, expire_on_commit=False)
    monkeypatch.setattr(tasks_module, "SessionLocal", test_session_local)
    monkeypatch.setattr(pipeline_module, "EmbeddingClient", lambda *a, **kw: FakeEmbeddingClient())

    async_result = tasks_module.ingest_github_repo_task.apply(
        kwargs={"repo_url": "file:///nonexistent/does-not-exist"}
    )

    assert async_result.failed()

    review_tasks = db_session.execute(select(ReviewTask)).scalars().all()
    assert len(review_tasks) == 1
    review_task = review_tasks[0]
    assert review_task.status == ReviewTaskStatus.FAILED
    assert review_task.error is not None
    assert review_task.completed_at is not None
