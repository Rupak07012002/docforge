import logging
from dataclasses import asdict
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.checkpointer import get_default_checkpointer
from app.agents.drift.graph import build_drift_graph
from app.agents.update.graph import build_update_graph
from app.db.session import SessionLocal
from app.ingestion.pipeline import ingest_github_repo
from app.models.citation_edge import CitationEdge
from app.models.review_task import ReviewTask, ReviewTaskStatus
from app.models.webhook_event import WebhookEvent, WebhookEventStatus
from app.webhooks.github_events import extract_ingest_target
from app.webhooks.linear_ingest import ingest_linear_issue
from app.worker.celery_app import celery_app

logger = logging.getLogger("docforge.worker")


@celery_app.task(bind=True, name="ingestion.ingest_github_repo")
def ingest_github_repo_task(self, repo_url: str, ref: str = "HEAD") -> dict:
    with SessionLocal() as session:
        review_task = ReviewTask(
            task_type="ingest_github_repo",
            status=ReviewTaskStatus.RUNNING,
            celery_task_id=self.request.id,
            payload={"repo_url": repo_url, "ref": ref},
            started_at=datetime.now(UTC),
        )
        session.add(review_task)
        session.commit()

        try:
            result = ingest_github_repo(session, repo_url=repo_url, ref=ref)
        except Exception as exc:
            review_task.status = ReviewTaskStatus.FAILED
            review_task.error = str(exc)
            review_task.completed_at = datetime.now(UTC)
            session.commit()
            logger.exception("ingestion failed for %s", repo_url)
            raise

        review_task.status = ReviewTaskStatus.SUCCEEDED
        review_task.result = asdict(result)
        review_task.completed_at = datetime.now(UTC)
        session.commit()

        return asdict(result)


def _enqueue_drift_checks(session: Session, changed_chunk_ids: list[str]) -> list[str]:
    """Only enqueues DriftDetect for chunks that actually have citing docs
    (via citation_edge) - no citers means nothing downstream to check."""
    enqueued: list[str] = []
    for chunk_id in changed_chunk_ids:
        has_citer = session.execute(
            select(CitationEdge.id).where(CitationEdge.target_chunk_id == UUID(chunk_id)).limit(1)
        ).first()
        if has_citer is not None:
            run_drift_detect_task.delay(changed_chunk_id=chunk_id)
            enqueued.append(chunk_id)
    return enqueued


@celery_app.task(bind=True, name="webhooks.handle_github")
def handle_github_webhook_task(self, webhook_event_id: str) -> dict:
    with SessionLocal() as session:
        event = session.get(WebhookEvent, UUID(webhook_event_id))
        assert event is not None

        target = extract_ingest_target(event.event_type, event.payload)
        if target is None:
            event.status = WebhookEventStatus.PROCESSED
            event.processed_at = datetime.now(UTC)
            session.commit()
            return {"skipped": True}

        repo_url, ref = target
        review_task = ReviewTask(
            task_type="ingest_github_repo",
            status=ReviewTaskStatus.RUNNING,
            celery_task_id=self.request.id,
            payload={
                "repo_url": repo_url,
                "ref": ref,
                "triggered_by": "github_webhook",
                "webhook_event_id": webhook_event_id,
            },
            started_at=datetime.now(UTC),
        )
        session.add(review_task)
        session.commit()

        try:
            result = ingest_github_repo(session, repo_url=repo_url, ref=ref)
        except Exception as exc:
            review_task.status = ReviewTaskStatus.FAILED
            review_task.error = str(exc)
            review_task.completed_at = datetime.now(UTC)
            event.status = WebhookEventStatus.FAILED
            event.error = str(exc)
            event.processed_at = datetime.now(UTC)
            session.commit()
            logger.exception("github webhook ingestion failed for %s", repo_url)
            raise

        review_task.status = ReviewTaskStatus.SUCCEEDED
        review_task.result = asdict(result)
        review_task.completed_at = datetime.now(UTC)

        enqueued = _enqueue_drift_checks(session, result.changed_chunk_ids)

        event.status = WebhookEventStatus.PROCESSED
        event.processed_at = datetime.now(UTC)
        session.commit()

        return {"ingestion": asdict(result), "drift_checks_enqueued": enqueued}


@celery_app.task(bind=True, name="webhooks.handle_linear")
def handle_linear_webhook_task(self, webhook_event_id: str) -> dict:
    with SessionLocal() as session:
        event = session.get(WebhookEvent, UUID(webhook_event_id))
        assert event is not None

        if event.payload.get("type") != "Issue" or event.payload.get("action") not in ("create", "update"):
            event.status = WebhookEventStatus.PROCESSED
            event.processed_at = datetime.now(UTC)
            session.commit()
            return {"skipped": True}

        review_task = ReviewTask(
            task_type="ingest_linear_issue",
            status=ReviewTaskStatus.RUNNING,
            celery_task_id=self.request.id,
            payload={
                "triggered_by": "linear_webhook",
                "webhook_event_id": webhook_event_id,
                "identifier": (event.payload.get("data") or {}).get("identifier"),
            },
            started_at=datetime.now(UTC),
        )
        session.add(review_task)
        session.commit()

        try:
            result = ingest_linear_issue(session, event.payload)
        except Exception as exc:
            review_task.status = ReviewTaskStatus.FAILED
            review_task.error = str(exc)
            review_task.completed_at = datetime.now(UTC)
            event.status = WebhookEventStatus.FAILED
            event.error = str(exc)
            event.processed_at = datetime.now(UTC)
            session.commit()
            logger.exception("linear webhook ingestion failed for delivery %s", event.delivery_key)
            raise

        review_task.status = ReviewTaskStatus.SUCCEEDED
        review_task.result = asdict(result) if result else None
        review_task.completed_at = datetime.now(UTC)

        enqueued: list[str] = []
        if result is not None and result.changed:
            enqueued = _enqueue_drift_checks(session, result.changed_chunk_ids)

        event.status = WebhookEventStatus.PROCESSED
        event.processed_at = datetime.now(UTC)
        session.commit()

        return {"ingestion": asdict(result) if result else None, "drift_checks_enqueued": enqueued}


@celery_app.task(bind=True, name="agents.run_drift_detect")
def run_drift_detect_task(self, changed_chunk_id: str) -> dict:
    graph = build_drift_graph(checkpointer=get_default_checkpointer())
    config = {"configurable": {"thread_id": f"drift-{changed_chunk_id}-{self.request.id}"}}
    final_state = graph.invoke({"changed_chunk_id": changed_chunk_id}, config=config)

    results = final_state.get("results", [])
    flagged = [r for r in results if r.get("flagged")]
    for flagged_result in flagged:
        run_update_propose_task.delay(
            stale_doc_id=flagged_result["doc_id"],
            new_source_chunk_id=changed_chunk_id,
        )

    return {"results": results, "update_proposals_enqueued": len(flagged)}


@celery_app.task(bind=True, name="agents.run_update_propose")
def run_update_propose_task(self, stale_doc_id: str, new_source_chunk_id: str) -> dict:
    graph = build_update_graph(checkpointer=get_default_checkpointer())
    config = {"configurable": {"thread_id": f"update-{stale_doc_id}-{self.request.id}"}}
    final_state = graph.invoke(
        {"stale_doc_id": stale_doc_id, "new_source_chunk_id": new_source_chunk_id}, config=config
    )
    return {"doc_id": final_state.get("doc_id"), "review_task_id": final_state.get("review_task_id")}
