from __future__ import annotations

import hashlib
import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_session
from app.webhooks.security import verify_github_signature, verify_linear_signature
from app.webhooks.service import record_webhook_event
from app.worker.tasks import handle_github_webhook_task, handle_linear_webhook_task

router = APIRouter()
logger = logging.getLogger("docforge.webhooks")


@router.post("/webhooks/github", status_code=202)
async def github_webhook(request: Request, session: Session = Depends(get_session)) -> dict:
    raw_body = await request.body()
    signature = request.headers.get("X-Hub-Signature-256")
    if not verify_github_signature(settings.github_webhook_secret, raw_body, signature):
        raise HTTPException(status_code=401, detail="invalid or missing signature")

    delivery_key = request.headers.get("X-GitHub-Delivery")
    if not delivery_key:
        raise HTTPException(status_code=400, detail="missing X-GitHub-Delivery header")
    event_type = request.headers.get("X-GitHub-Event", "unknown")

    try:
        payload = json.loads(raw_body)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="invalid JSON body") from exc

    event, is_new = record_webhook_event(
        session, source="github", event_type=event_type, delivery_key=delivery_key, payload=payload
    )
    if is_new:
        handle_github_webhook_task.delay(webhook_event_id=str(event.id))
    else:
        logger.info("duplicate github delivery %s, skipping", delivery_key)

    return {"status": "accepted", "duplicate": not is_new}


@router.post("/webhooks/linear", status_code=202)
async def linear_webhook(request: Request, session: Session = Depends(get_session)) -> dict:
    raw_body = await request.body()
    signature = request.headers.get("Linear-Signature")
    if not verify_linear_signature(settings.linear_webhook_secret, raw_body, signature):
        raise HTTPException(status_code=401, detail="invalid or missing signature")

    try:
        payload = json.loads(raw_body)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="invalid JSON body") from exc

    event_type = payload.get("type", "unknown")
    # Linear doesn't send a dedicated per-delivery id header; the raw body
    # hash is a reliable idempotency key since an exact redelivery has
    # identical bytes.
    delivery_key = hashlib.sha256(raw_body).hexdigest()

    event, is_new = record_webhook_event(
        session, source="linear", event_type=event_type, delivery_key=delivery_key, payload=payload
    )
    if is_new:
        handle_linear_webhook_task.delay(webhook_event_id=str(event.id))
    else:
        logger.info("duplicate linear delivery %s, skipping", delivery_key)

    return {"status": "accepted", "duplicate": not is_new}
