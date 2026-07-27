from sqlalchemy import select

from app.models.webhook_event import WebhookEvent, WebhookEventStatus
from app.webhooks.service import record_webhook_event


def test_record_webhook_event_creates_a_new_row(db_session):
    event, is_new = record_webhook_event(
        db_session,
        source="github",
        event_type="push",
        delivery_key="delivery-1",
        payload={"ref": "refs/heads/main"},
    )

    assert is_new is True
    assert event.status == WebhookEventStatus.RECEIVED
    assert db_session.execute(select(WebhookEvent)).scalars().all() == [event]


def test_record_webhook_event_is_idempotent_on_redelivery(db_session):
    first, first_is_new = record_webhook_event(
        db_session, source="github", event_type="push", delivery_key="delivery-1", payload={"n": 1}
    )
    second, second_is_new = record_webhook_event(
        db_session, source="github", event_type="push", delivery_key="delivery-1", payload={"n": 2}
    )

    assert first_is_new is True
    assert second_is_new is False
    assert second.id == first.id
    assert second.payload == {"n": 1}  # original payload, not overwritten by the "redelivery"
    assert len(db_session.execute(select(WebhookEvent)).scalars().all()) == 1


def test_record_webhook_event_scopes_idempotency_per_source(db_session):
    github_event, github_is_new = record_webhook_event(
        db_session, source="github", event_type="push", delivery_key="same-key", payload={}
    )
    linear_event, linear_is_new = record_webhook_event(
        db_session, source="linear", event_type="Issue", delivery_key="same-key", payload={}
    )

    assert github_is_new is True
    assert linear_is_new is True
    assert github_event.id != linear_event.id
