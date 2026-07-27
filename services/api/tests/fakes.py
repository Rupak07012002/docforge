class FakeLLMClient:
    """Deterministic stand-in for app.core.llm.LLMClient. Scripted per
    route: each call to .complete(route, ...) pops the next response queued
    for that route, falling back to `default` once the queue is empty."""

    def __init__(self, responses: dict[str, list[str]] | None = None, default: str = "{}") -> None:
        self._responses = {route: list(queue) for route, queue in (responses or {}).items()}
        self._default = default
        self.calls: list[tuple[str, list[dict]]] = []

    def complete(self, route: str, messages: list[dict], **kwargs) -> str:
        self.calls.append((route, messages))
        queue = self._responses.get(route)
        if queue:
            return queue.pop(0)
        return self._default
