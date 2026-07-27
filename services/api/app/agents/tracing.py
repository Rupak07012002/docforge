from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

from langfuse.decorators import observe

import app.core.langfuse  # noqa: F401  (import for its litellm success_callback side effect)

F = TypeVar("F", bound=Callable)


def traced_node(name: str) -> Callable[[F], F]:
    """Wraps a LangGraph node function so every invocation emits a Langfuse
    span carrying its state input/output. Nested litellm calls (see
    litellm.success_callback wiring in app/core/langfuse.py) automatically
    attach as generation spans under this node's span, carrying
    model/tokens/cost/latency without any extra plumbing per node."""

    def decorator(fn: F) -> F:
        return observe(name=name)(fn)

    return decorator
