from types import SimpleNamespace

import app.core.llm as llm_module
from app.core.llm import LLMClient


def _fake_response(content: str):
    message = SimpleNamespace(content=content)
    choice = SimpleNamespace(message=message)
    return SimpleNamespace(choices=[choice])


def test_complete_resolves_route_to_configured_model(monkeypatch):
    captured = {}

    def fake_completion(**kwargs):
        captured.update(kwargs)
        return _fake_response("hello")

    monkeypatch.setattr(llm_module.litellm, "completion", fake_completion)

    client = LLMClient(api_base="http://proxy.local", api_key="sk-test")
    result = client.complete("reasoning", [{"role": "user", "content": "hi"}])

    assert result == "hello"
    assert captured["model"] == "reasoning"
    assert captured["api_base"] == "http://proxy.local"
    assert captured["api_key"] == "sk-test"
    assert captured["messages"] == [{"role": "user", "content": "hi"}]


def test_complete_uses_distinct_models_per_route(monkeypatch):
    seen_models = []

    def fake_completion(**kwargs):
        seen_models.append(kwargs["model"])
        return _fake_response("ok")

    monkeypatch.setattr(llm_module.litellm, "completion", fake_completion)

    client = LLMClient()
    for route in ("reasoning", "draft", "classify"):
        client.complete(route, [{"role": "user", "content": "hi"}])

    assert seen_models == ["reasoning", "draft", "classify"]
