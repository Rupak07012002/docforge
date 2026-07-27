import pytest
from fastapi.testclient import TestClient

from app import main as main_module


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr(main_module, "check_langfuse_connection", lambda: True)
    monkeypatch.setattr(main_module.langfuse_client, "flush", lambda: None)

    with TestClient(main_module.app) as test_client:
        yield test_client
