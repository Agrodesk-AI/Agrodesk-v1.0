"""OpenAI LLM provider — Chat Completions API via httpx."""

from __future__ import annotations

import json
import logging
from typing import Any

import httpx

from packages.llm.base import LLMError, LLMResult

log = logging.getLogger("llm.openai")

API_URL = "https://api.openai.com/v1/chat/completions"

# Per-million-token pricing (input, output).
_PRICING: dict[str, tuple[float, float]] = {
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
    "gpt-4.1-mini": (0.40, 1.60),
    "gpt-4.1": (2.00, 8.00),
}


def _cost(model: str, tokens_in: int, tokens_out: int) -> float:
    for name, (pin, pout) in _PRICING.items():
        if model.startswith(name):
            return (tokens_in * pin + tokens_out * pout) / 1_000_000
    return 0.0


class OpenAILLMProvider:
    """Call OpenAI Chat Completions for structured JSON output."""

    name = "openai"

    def __init__(self, *, api_key: str) -> None:
        self._client = httpx.AsyncClient(
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=60.0,
        )

    async def complete_json(
        self,
        *,
        model: str,
        system: str,
        messages: list[dict[str, str]],
        schema: dict[str, Any],
    ) -> LLMResult:
        """Send a chat completion with json_object response format."""
        oai_messages = [{"role": "system", "content": system}, *messages]
        payload: dict[str, Any] = {
            "model": model,
            "messages": oai_messages,
            "response_format": {"type": "json_object"},
            "max_tokens": 1024,
        }
        try:
            resp = await self._client.post(API_URL, json=payload)
        except httpx.HTTPError as exc:
            raise LLMError(f"openai_http: {exc}") from exc

        if resp.status_code == 429:
            raise LLMError("openai_rate_limit")
        if resp.status_code >= 500:
            raise LLMError(f"openai_{resp.status_code}")
        if resp.status_code != 200:
            log.error("OpenAI %s: %s", resp.status_code, resp.text[:500])
            raise LLMError(f"openai_{resp.status_code}: {resp.text[:200]}")

        body = resp.json()
        usage = body.get("usage", {})
        tokens_in = usage.get("prompt_tokens", 0)
        tokens_out = usage.get("completion_tokens", 0)

        text = body["choices"][0]["message"]["content"]
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise LLMError(f"openai_bad_json: {exc}") from exc

        return LLMResult(
            data=data,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cost_usd=_cost(model, tokens_in, tokens_out),
            raw=body,
        )
