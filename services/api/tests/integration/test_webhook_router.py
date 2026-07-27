import hashlib
import hmac
import json

import pytest
from fastapi.testclient import TestClient

from app import main as main_module
from app.core.config import settings
from app.db.session import get_session
from app.worker import tasks as tasks_module

GITHUB_SECRET = "test-github-webhook-secret"
LINEAR_SECRET = "test-linear-webhook-secret"


def _github_signature(body: bytes) -> str:
    return "sha256=" + hmac.new(GITHUB_SECRET.encode(), body, hashlib.sha256).hexdigest()


def _linear_signature(body: bytes) -> str:
    return hmac.new(LINEAR_SECRET.encode(), body, hashlib.sha256).hexdigest()


@pytest.fixture()
def webhook_client(db_session, monkeypatch):
    monkeypatch.setattr(settings, "github_webhook_secret", GITHUB_SECRET)
    monkeypatch.setattr(settings, "linear_webhook_secret", LINEAR_SECRET)
    monkeypatch.setattr(main_module, "check_langfuse_connection", lambda: True)
    monkeypatch.setattr(main_module.langfuse_client, "flush", lambda: None)

    def _override_get_session():
        yield db_session

    main_module.app.dependency_overrides[get_session] = _override_get_session
    try:
        with TestClient(main_module.app) as client:
            yield client
    finally:
        main_module.app.dependency_overrides.pop(get_session, None)


def test_github_webhook_rejects_invalid_signature(webhook_client):
    body = json.dumps({"ref": "refs/heads/main"}).encode()
    response = webhook_client.post(
        "/api/webhooks/github",
        content=body,
        headers={
            "X-Hub-Signature-256": "sha256=" + "0" * 64,
            "X-GitHub-Delivery": "delivery-invalid",
            "X-GitHub-Event": "push",
            "Content-Type": "application/json",
        },
    )
    assert response.status_code == 401


def test_github_webhook_rejects_missing_delivery_header(webhook_client):
    body = json.dumps({"ref": "refs/heads/main"}).encode()
    response = webhook_client.post(
        "/api/webhooks/github",
        content=body,
        headers={
            "X-Hub-Signature-256": _github_signature(body),
            "X-GitHub-Event": "push",
            "Content-Type": "application/json",
        },
    )
    assert response.status_code == 400


def test_github_webhook_accepts_valid_signature_and_enqueues_once(webhook_client, monkeypatch):
    enqueued: list[str] = []
    monkeypatch.setattr(
        tasks_module.handle_github_webhook_task,
        "delay",
        lambda webhook_event_id: enqueued.append(webhook_event_id),
    )

    body = json.dumps(
        {
            "ref": "refs/heads/main",
            "repository": {"default_branch": "main", "clone_url": "https://github.com/acme/widgets.git"},
        }
    ).encode()
    headers = {
        "X-Hub-Signature-256": _github_signature(body),
        "X-GitHub-Delivery": "delivery-accept",
        "X-GitHub-Event": "push",
        "Content-Type": "application/json",
    }

    response = webhook_client.post("/api/webhooks/github", content=body, headers=headers)

    assert response.status_code == 202
    assert response.json() == {"status": "accepted", "duplicate": False}
    assert len(enqueued) == 1


def test_github_webhook_redelivery_is_idempotent(webhook_client, monkeypatch):
    enqueued: list[str] = []
    monkeypatch.setattr(
        tasks_module.handle_github_webhook_task,
        "delay",
        lambda webhook_event_id: enqueued.append(webhook_event_id),
    )

    body = json.dumps(
        {"ref": "refs/heads/main", "repository": {"default_branch": "main", "clone_url": "x"}}
    ).encode()
    headers = {
        "X-Hub-Signature-256": _github_signature(body),
        "X-GitHub-Delivery": "delivery-redeliver",
        "X-GitHub-Event": "push",
        "Content-Type": "application/json",
    }

    first = webhook_client.post("/api/webhooks/github", content=body, headers=headers)
    second = webhook_client.post("/api/webhooks/github", content=body, headers=headers)

    assert first.json()["duplicate"] is False
    assert second.json()["duplicate"] is True
    assert len(enqueued) == 1  # redelivery did not re-enqueue processing


def test_linear_webhook_rejects_invalid_signature(webhook_client):
    body = json.dumps({"type": "Issue", "action": "update", "data": {"identifier": "ENG-1"}}).encode()
    response = webhook_client.post(
        "/api/webhooks/linear",
        content=body,
        headers={"Linear-Signature": "0" * 64, "Content-Type": "application/json"},
    )
    assert response.status_code == 401


def test_linear_webhook_accepts_valid_signature_and_enqueues(webhook_client, monkeypatch):
    enqueued: list[str] = []
    monkeypatch.setattr(
        tasks_module.handle_linear_webhook_task,
        "delay",
        lambda webhook_event_id: enqueued.append(webhook_event_id),
    )

    body = json.dumps(
        {
            "type": "Issue",
            "action": "update",
            "data": {"identifier": "ENG-42", "title": "Fix the thing", "description": "It's broken."},
        }
    ).encode()
    headers = {"Linear-Signature": _linear_signature(body), "Content-Type": "application/json"}

    response = webhook_client.post("/api/webhooks/linear", content=body, headers=headers)

    assert response.status_code == 202
    assert response.json() == {"status": "accepted", "duplicate": False}
    assert len(enqueued) == 1
