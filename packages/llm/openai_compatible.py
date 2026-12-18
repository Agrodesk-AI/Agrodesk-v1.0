"""OpenAI-compatible chat completions provider.

One adapter covers every vendor that speaks `POST {base_url}/chat/completions`:
OpenAI, Azure-style gateways, OpenRouter, Groq, DeepSeek, Together, and local
servers (Ollama, vLLM, LM Studio). JSON mode is requested, but the reply is still
parsed defensively: a model that wraps its JSON in a code fence, or returns prose,
must become an `LLMError` so the agent can hand off instead of replying garbage.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re

import httpx

from packages.llm.base import LLMError, LLMResult

log = logging.getLogger("llm.openai_compatible")

# Transient failures worth another attempt: throttling, timeouts, upstream outages.
RETRYABLE_STATUS = {408, 409, 425, 429, 500, 502, 503, 504}

# Some models still answer with ```json ... ``` even in JSON mode.
_FENCE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL)


class OpenAICompatibleProvider:
    """Implements `LLMProvider` against a configurable base URL."""

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        timeout: float = 30.0,
        max_retries: int = 2,
        json_mode: bool = True,
        temperature: float = 0.2,
        max_output_tokens: int = 700,
        pricing: dict[str, dict[str, float]] | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
        retry_delay: float = 1.0,
    ) -> None:
        self._url = f"{base_url.rstrip('/')}/chat/completions"
        self._key = api_key
        self._timeout = timeout
        self._max_retries = max(0, max_retries)
        self._json_mode = json_mode
        self._temperature = temperature
        self._max_output_tokens = max_output_tokens
        # model id -> {"in": usd per 1M prompt tokens, "out": usd per 1M completion tokens}
        self._pricing = pricing or {}
        self._transport = transport  # tests pass a mock
        self._retry_delay = retry_delay

    async def complete_json(
        self, *, model: str, system: str, messages: list[dict], schema: dict
    ) -> LLMResult:
        """Ask for one JSON object. `schema` documents the shape; the caller validates it."""
        body: dict = {
            "model": model,
            "messages": [{"role": "system", "content": system}, *messages],
            "temperature": self._temperature,
            "max_tokens": self._max_output_tokens,
        }
        if self._json_mode:
            # Widely supported subset of structured output; not every vendor has json_schema.
            body["response_format"] = {"type": "json_object"}

        data = await self._post(body)
        content = self._content(data)
        parsed = self._parse(content, model)
        tokens_in, tokens_out = self._usage(data)
        return LLMResult(
            data=parsed,
            model=str(data.get("model") or model),
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cost_usd=self._cost(model, tokens_in, tokens_out),
        )

    async def _post(self, body: dict) -> dict:
        """POST with bounded exponential backoff; raise `LLMError` when attempts run out."""
        last_error = "llm_error"
        for attempt in range(self._max_retries + 1):
            if attempt:
                await asyncio.sleep(self._retry_delay * (2 ** (attempt - 1)))
            try:
                # New client per call: each Celery task runs its own event loop.
                async with httpx.AsyncClient(
                    transport=self._transport, timeout=self._timeout
                ) as client:
                    res = await client.post(
                        self._url, json=body, headers=self._headers()
                    )
            except httpx.HTTPError as e:
                last_error = f"network:{type(e).__name__}"
                log.warning("llm attempt %s failed: %s", attempt + 1, last_error)
                continue

            if res.is_success:
                try:
                    data = res.json()
                except ValueError as e:
                    raise LLMError("llm_invalid_response_body") from e
                if not isinstance(data, dict):
                    raise LLMError("llm_invalid_response_body")
                return data

            if res.status_code in RETRYABLE_STATUS:
                last_error = f"http:{res.status_code}"
                log.warning("llm attempt %s failed: %s", attempt + 1, last_error)
                continue

            # 400/401/403/404 are configuration or prompt problems: retrying won't help.
            raise LLMError(f"llm_http:{res.status_code}")

        raise LLMError(f"llm_retries_exhausted:{last_error}")

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self._key:
            headers["Authorization"] = f"Bearer {self._key}"
        return headers

    @staticmethod
    def _content(data: dict) -> str:
        """Pull the assistant text out of a chat completion response."""
        choices = data.get("choices") or []
        if not choices:
            raise LLMError("llm_no_choices")
        content = (choices[0].get("message") or {}).get("content")
        if not isinstance(content, str) or not content.strip():
            raise LLMError("llm_empty_content")
        return content

    @staticmethod
    def _parse(content: str, model: str) -> dict:
        """Accept bare JSON or a fenced block; anything else is a failed draft."""
        text = content.strip()
        fenced = _FENCE.match(text)
        if fenced:
            text = fenced.group(1)
        try:
            parsed = json.loads(text)
        except ValueError as e:
            log.warning("llm returned non-JSON for %s", model)
            raise LLMError("llm_invalid_json") from e
        if not isinstance(parsed, dict):
            raise LLMError("llm_json_not_object")
        return parsed

    @staticmethod
    def _usage(data: dict) -> tuple[int, int]:
        usage = data.get("usage") or {}
        try:
            return int(usage.get("prompt_tokens") or 0), int(
                usage.get("completion_tokens") or 0
            )
        except (TypeError, ValueError):
            return 0, 0

    def _cost(self, model: str, tokens_in: int, tokens_out: int) -> float:
        """Price a run from config, so the agent_runs cost column is real, not a guess."""
        price = self._pricing.get(model) or {}
        try:
            per_in = float(price.get("in", 0))
            per_out = float(price.get("out", 0))
        except (TypeError, ValueError):
            return 0.0
        return (tokens_in * per_in + tokens_out * per_out) / 1_000_000
