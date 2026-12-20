"""Anthropic (Claude) LLM provider — Messages API via httpx.

Same contract as `OpenAICompatibleProvider`: bounded retries with exponential backoff,
timeouts, pricing from config, and every failure surfaces as `LLMError` with a stable
code so the fallback wrapper (AGT-02) can decide whether another vendor is worth trying.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import httpx

from packages.llm.base import LLMError, LLMResult, parse_json_object

log = logging.getLogger("llm.anthropic")

API_URL = "https://api.anthropic.com/v1/messages"
API_VERSION = "2023-06-01"

RETRYABLE_STATUS = {408, 409, 425, 429, 500, 502, 503, 504, 529}

# Fallback per-million-token pricing when LLM_PRICING has no entry for the model.
_FAMILY_PRICING: dict[str, tuple[float, float]] = {
    "claude-haiku": (1.00, 5.00),
    "claude-sonnet": (3.00, 15.00),
    "claude-opus": (5.00, 25.00),
}


def _family_cost(model: str, tokens_in: int, tokens_out: int) -> float:
    for prefix, (pin, pout) in _FAMILY_PRICING.items():
        if model.startswith(prefix):
            return (tokens_in * pin + tokens_out * pout) / 1_000_000
    return 0.0


class AnthropicLLMProvider:
    """Call Claude via the Anthropic Messages API."""

    name = "anthropic"

    def __init__(
        self,
        *,
        api_key: str,
        timeout: float = 30.0,
        max_retries: int = 2,
        max_output_tokens: int = 1024,
        pricing: dict[str, dict[str, float]] | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
        retry_delay: float = 1.0,
        base_url: str = "https://api.anthropic.com/v1",
    ) -> None:
        self._api_key = api_key
        self._url = f"{base_url.rstrip('/')}/messages"
        self._timeout = timeout
        self._max_retries = max(0, max_retries)
        self._max_output_tokens = max_output_tokens
        self._pricing = pricing or {}
        self._transport = transport
        self._retry_delay = retry_delay

    async def complete_json(
        self,
        *,
        model: str,
        system: str,
        messages: list[dict[str, str]],
        schema: dict[str, Any],
    ) -> LLMResult:
        """Send a Messages API request; extract JSON from the response text."""
        payload: dict[str, Any] = {
            "model": model,
            "max_tokens": self._max_output_tokens,
            "system": system,
            "messages": [
                {"role": m.get("role", "user"), "content": m.get("content", "")}
                for m in (messages or [{"role": "user", "content": "(empty)"}])
            ],
        }
        body = await self._post(payload)
        tokens_in = int((body.get("usage") or {}).get("input_tokens") or 0)
        tokens_out = int((body.get("usage") or {}).get("output_tokens") or 0)
        text = "".join(
            block.get("text", "")
            for block in body.get("content", [])
            if block.get("type") == "text"
        )
        if not text.strip():
            raise LLMError("llm_empty_content")
        data = parse_json_object(text, model)
        return LLMResult(
            data=data,
            model=str(body.get("model") or model),
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cost_usd=self._cost(model, tokens_in, tokens_out),
            raw=body,
            provider=self.name,
        )

    async def _post(self, payload: dict[str, Any]) -> dict[str, Any]:
        headers = {
            "x-api-key": self._api_key,
            "anthropic-version": API_VERSION,
            "content-type": "application/json",
        }
        last_error = "llm_error"
        for attempt in range(self._max_retries + 1):
            if attempt:
                await asyncio.sleep(self._retry_delay * (2 ** (attempt - 1)))
            try:
                async with httpx.AsyncClient(
                    transport=self._transport, timeout=self._timeout
                ) as client:
                    res = await client.post(self._url, json=payload, headers=headers)
            except httpx.HTTPError as exc:
                last_error = (
                    "llm_timeout"
                    if isinstance(exc, httpx.TimeoutException)
                    else f"network:{type(exc).__name__}"
                )
                log.warning("anthropic attempt %s failed: %s", attempt + 1, last_error)
                continue

            if res.is_success:
                try:
                    body = res.json()
                except ValueError as exc:
                    raise LLMError("llm_invalid_response_body") from exc
                if not isinstance(body, dict):
                    raise LLMError("llm_invalid_response_body")
                return body

            if res.status_code in RETRYABLE_STATUS:
                last_error = f"llm_http:{res.status_code}"
                log.warning("anthropic attempt %s failed: %s", attempt + 1, last_error)
                continue

            log.error("Anthropic HTTP %s", res.status_code)
            raise LLMError(f"llm_http:{res.status_code}")

        raise LLMError(f"llm_retries_exhausted:{last_error}")

    def _cost(self, model: str, tokens_in: int, tokens_out: int) -> float:
        price = self._pricing.get(model) or {}
        try:
            per_in = float(price.get("in", price.get("input", 0)))
            per_out = float(price.get("out", price.get("output", 0)))
        except (TypeError, ValueError):
            per_in = per_out = 0.0
        if per_in or per_out:
            return (tokens_in * per_in + tokens_out * per_out) / 1_000_000
        return _family_cost(model, tokens_in, tokens_out)
