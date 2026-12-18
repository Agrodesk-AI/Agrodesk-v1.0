from __future__ import annotations

from app.core.config import settings

from packages.channels.embeddings.base import EmbeddingProvider
from packages.channels.embeddings.fake import FakeEmbeddingProvider

_provider: EmbeddingProvider | None = None


def get_embedding_provider() -> EmbeddingProvider:
    """Return the configured embedding provider singleton."""
    global _provider
    if _provider is None:
        name = (settings.embedding_provider or "fake").lower()
        if name == "fake":
            _provider = FakeEmbeddingProvider(dims=settings.embedding_dims)
        elif name == "openai":
            from packages.channels.embeddings.openai import OpenAIEmbeddingProvider

            _provider = OpenAIEmbeddingProvider(
                api_key=settings.openai_api_key,
                model=settings.embedding_model,
                dims=settings.embedding_dims,
            )
        elif name == "cohere":
            from packages.channels.embeddings.cohere import CohereEmbeddingProvider

            _provider = CohereEmbeddingProvider(
                api_key=settings.cohere_api_key,
                model=settings.embedding_model,
                dims=settings.embedding_dims,
            )
        else:
            raise RuntimeError(f"unknown embedding_provider: {name}")
    return _provider


def reset_provider() -> None:
    global _provider
    _provider = None
