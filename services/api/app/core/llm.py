from __future__ import annotations

from collections.abc import Iterator
from typing import Literal

import litellm

from app.core.config import settings

LLMRoute = Literal["reasoning", "draft", "classify"]

_ROUTE_TO_MODEL = {
    "reasoning": lambda: settings.litellm_reasoning_model,
    "draft": lambda: settings.litellm_draft_model,
    "classify": lambda: settings.litellm_classify_model,
}


class LLMClient:
    """Thin wrapper around a LiteLLM gateway's chat completions endpoint.

    Callers pick a route ("reasoning" | "draft" | "classify") rather than a
    provider model id — the proxy (infra/litellm/config.yaml) resolves the
    route to an actual Claude model and handles fallback routing.
    """

    def __init__(self, api_base: str | None = None, api_key: str | None = None) -> None:
        self.api_base = api_base or settings.litellm_api_base
        self.api_key = api_key or settings.litellm_api_key

    def complete(self, route: LLMRoute, messages: list[dict[str, str]], **kwargs) -> str:
        model = _ROUTE_TO_MODEL[route]()
        response = litellm.completion(
            model=model,
            messages=messages,
            api_base=self.api_base,
            api_key=self.api_key,
            # See the matching comment in app/ingestion/embeddings.py -
            # required so litellm's SDK speaks OpenAI's request format to
            # our proxy instead of trying (and failing) to infer a
            # provider from a bare alias like "reasoning".
            custom_llm_provider="openai",
            **kwargs,
        )
        return response.choices[0].message.content

    def stream_complete(self, route: LLMRoute, messages: list[dict[str, str]], **kwargs) -> Iterator[str]:
        """Yields text deltas as they arrive, for SSE/streaming responses."""
        model = _ROUTE_TO_MODEL[route]()
        response = litellm.completion(
            model=model,
            messages=messages,
            api_base=self.api_base,
            api_key=self.api_key,
            custom_llm_provider="openai",
            stream=True,
            **kwargs,
        )
        for chunk in response:
            delta = chunk.choices[0].delta.content
            if delta:
                yield delta
