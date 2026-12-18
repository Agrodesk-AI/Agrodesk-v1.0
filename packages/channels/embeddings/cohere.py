"""Cohere embedding provider — embed-multilingual-v3.0 (confirmed hi/mr)."""

from __future__ import annotations

import logging

import httpx

log = logging.getLogger("embeddings.cohere")

COHERE_URL = "https://api.cohere.com/v2/embed"


class CohereEmbeddingProvider:
    """Embed via Cohere API — best confirmed Hindi/Marathi support."""

    name = "cohere"

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "embed-multilingual-v3.0",
        dims: int = 384,
        input_type: str = "search_document",
    ) -> None:
        self.dims = dims
        self._model = model
        self._input_type = input_type
        self._client = httpx.AsyncClient(
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            timeout=30.0,
        )

    async def embed(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of texts, returns one vector per text."""
        resp = await self._client.post(
            COHERE_URL,
            json={
                "texts": texts,
                "model": self._model,
                "input_type": self._input_type,
                "embedding_types": ["float"],
                "truncate": "END",
            },
        )
        if resp.status_code != 200:
            log.error("Cohere embed %s: %s", resp.status_code, resp.text[:500])
            raise RuntimeError(f"Cohere embedding failed: {resp.status_code}")
        data = resp.json()
        return data["embeddings"]["float"]
