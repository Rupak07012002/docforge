import random

from app.models.doc_chunk import EMBEDDING_DIM


class FakeEmbeddingClient:
    """Deterministic stand-in for the real LiteLLM-backed EmbeddingClient,
    so tests don't need a live gateway or API key. Tracks calls so tests can
    assert unchanged chunks are never re-embedded. Vectors are sized to match
    the doc_chunk.embedding column (fixed-dimension pgvector column)."""

    def __init__(self, *args, **kwargs) -> None:
        self.model = "fake-embedding-model"
        self.calls: list[list[str]] = []

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.calls.append(list(texts))
        return [self._vector_for(text) for text in texts]

    @staticmethod
    def _vector_for(text: str) -> list[float]:
        rng = random.Random(text)
        return [rng.uniform(-1.0, 1.0) for _ in range(EMBEDDING_DIM)]
