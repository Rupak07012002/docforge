from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.webhook_event import WebhookEvent, WebhookEventStatus


def record_webhook_event(
    session: Session,
    *,
    source: str,
    event_type: str,
    delivery_key: str,
    payload: dict,
) -> tuple[WebhookEvent, bool]:
    """Idempotently records an inbound webhook delivery. Returns
    (event, is_new) - callers should only enqueue processing when
    is_new is True; a redelivery of a (source, delivery_key) we've already
    seen returns the original row untouched.

    The SELECT-then-INSERT is just an optimization for the common case;
    the (source, delivery_key) unique constraint is what actually
    guarantees idempotency under concurrent/near-simultaneous deliveries.
    """
    existing = session.execute(
        select(WebhookEvent).where(
            WebhookEvent.source == source, WebhookEvent.delivery_key == delivery_key
        )
    ).scalar_one_or_none()
    if existing is not None:
        return existing, False

    event = WebhookEvent(
        source=source,
        event_type=event_type,
        delivery_key=delivery_key,
        payload=payload,
        status=WebhookEventStatus.RECEIVED,
    )
    session.add(event)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        existing = session.execute(
            select(WebhookEvent).where(
                WebhookEvent.source == source, WebhookEvent.delivery_key == delivery_key
            )
        ).scalar_one()
        return existing, False

    session.refresh(event)
    return event, True
