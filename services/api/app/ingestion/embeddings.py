from __future__ import annotations

import litellm

from app.core.config import settings

# text-embedding-3-small hard-rejects any single input over 8192 tokens.
# We don't have a tokenizer on hand here, so this uses a conservative
# characters-per-token estimate (code/punctuation-heavy text tokenizes
# denser than prose) to stay well under the limit. Truncating an oversized
# chunk (e.g. a whole-file fallback chunk, or one huge function) still
# yields a usable embedding of its first portion, rather than failing the
# whole ingestion run over one outlier chunk.
_MAX_EMBEDDING_CHARS = 20_000


class EmbeddingClient:
    """Thin wrapper around a LiteLLM gateway's embeddings endpoint."""

    def __init__(
        self,
        model: str | None = None,
        api_base: str | None = None,
        api_key: str | None = None,
    ) -> None:
        self.model = model or settings.litellm_embedding_model
        self.api_base = api_base or settings.litellm_api_base
        self.api_key = api_key or settings.litellm_api_key

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        texts = [t[:_MAX_EMBEDDING_CHARS] for t in texts]
        response = litellm.embedding(
            model=self.model,
            input=texts,
            api_base=self.api_base,
            api_key=self.api_key,
            # Our LiteLLM proxy exposes an OpenAI-compatible API and does
            # its own alias resolution (e.g. "embed" -> the real
            # provider/model) server-side - this tells litellm's SDK to
            # speak the OpenAI request format to api_base rather than
            # trying to infer a provider from the model string itself
            # (which fails since aliases like "embed" have no provider
            # prefix).
            custom_llm_provider="openai",
        )
        return [item["embedding"] for item in response.data]
