"""Anthropic (Claude) LLM provider — Messages API via httpx."""

from __future__ import annotations

import json
import logging
from typing import Any

import httpx

from packages.llm.base import LLMError, LLMResult

log = logging.getLogger("llm.anthropic")

API_URL = "https://api.anthropic.com/v1/messages"
API_VERSION = "2024-10-22"

# Per-million-token pricing (input, output) keyed by model-family prefix.
_PRICING: dict[str, tuple[float, float]] = {
    "claude-haiku": (0.10, 0.50),
    "claude-sonnet": (2.00, 10.00),
    "claude-opus": (4.00, 20.00),
}


def _cost(model: str, tokens_in: int, tokens_out: int) -> float:
    """Estimate cost in USD from token counts."""
    for prefix, (pin, pout) in _PRICING.items():
        if model.startswith(prefix):
            return (tokens_in * pin + tokens_out * pout) / 1_000_000
    return 0.0


class AnthropicLLMProvider:
    """Call Claude via the Anthropic Messages API."""

    name = "anthropic"

    def __init__(self, *, api_key: str) -> None:
        self._client = httpx.AsyncClient(
            headers={
                "x-api-key": api_key,
                "anthropic-version": API_VERSION,
                "content-type": "application/json",
            },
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
        """Send a chat completion; extract JSON from the response text."""
        payload: dict[str, Any] = {
            "model": model,
            "max_tokens": 1024,
            "system": system,
            "messages": messages or [{"role": "user", "content": "(empty)"}],
        }
        try:
            resp = await self._client.post(API_URL, json=payload)
        except httpx.HTTPError as exc:
            raise LLMError(f"anthropic_http: {exc}") from exc

        if resp.status_code == 429:
            raise LLMError("anthropic_rate_limit")
        if resp.status_code >= 500:
            raise LLMError(f"anthropic_{resp.status_code}")
        if resp.status_code != 200:
            log.error("Anthropic %s: %s", resp.status_code, resp.text[:500])
            raise LLMError(f"anthropic_{resp.status_code}: {resp.text[:200]}")

        body = resp.json()
        tokens_in = body.get("usage", {}).get("input_tokens", 0)
        tokens_out = body.get("usage", {}).get("output_tokens", 0)

        # Extract text from content blocks.
        text = ""
        for block in body.get("content", []):
            if block.get("type") == "text":
                text += block.get("text", "")

        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise LLMError(f"anthropic_bad_json: {exc}") from exc

        return LLMResult(
            data=data,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cost_usd=_cost(model, tokens_in, tokens_out),
            raw=body,
        )
