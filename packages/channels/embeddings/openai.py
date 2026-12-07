"""OpenAI embedding provider — text-embedding-3-small / 3-large."""

from __future__ import annotations

import logging

import httpx

log = logging.getLogger("embeddings.openai")

OPENAI_URL = "https://api.openai.com/v1/embeddings"


class OpenAIEmbeddingProvider:
    """Embed via OpenAI API."""

    name = "openai"

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "text-embedding-3-small",
        dims: int = 384,
    ) -> None:
        self.dims = dims
        self._model = model
        self._client = httpx.AsyncClient(
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=30.0,
        )

    async def embed(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of texts, returns one vector per text."""
        resp = await self._client.post(
            OPENAI_URL,
            json={
                "input": texts,
                "model": self._model,
                "dimensions": self.dims,
            },
        )
        if resp.status_code != 200:
            log.error("OpenAI embed %s: %s", resp.status_code, resp.text[:500])
            raise RuntimeError(f"OpenAI embedding failed: {resp.status_code}")
        data = resp.json()
        # Sort by index to preserve input order
        items = sorted(data["data"], key=lambda x: x["index"])
        return [item["embedding"] for item in items]
