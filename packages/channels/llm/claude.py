"""Claude implementation (Anthropic Python SDK, Messages API).

- Structured output via `output_config.format` (JSON schema from the Pydantic model),
  validated again with Pydantic on our side.
- Server-side refusal fallback (`fallbacks="default"`) is on by default; a refusal that
  survives it raises LLMRefusal so the agent hands off.
- Effort is explicit (Claude Opus 5.5 defaults to medium otherwise).
- The SDK retries transient errors itself (`max_retries`); whatever still fails becomes
  LLMUnavailable. Credentials come from the environment (ANTHROPIC_API_KEY).
"""

from __future__ import annotations

import copy
import logging
import time
from typing import Any

import anthropic
from pydantic import ValidationError

from packages.channels.llm import pricing
from packages.channels.llm.base import (
    LLMError,
    LLMInvalidOutput,
    LLMRefusal,
    LLMResult,
    LLMUnavailable,
    LLMUsage,
    T,
    Tier,
)

log = logging.getLogger(__name__)

FALLBACK_BETA = "server-side-fallback-2026-07-01"


def strict_json_schema(model: type) -> dict:
    """Pydantic JSON schema with `additionalProperties: false` on every object."""
    schema = copy.deepcopy(model.model_json_schema())

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            if node.get("type") == "object" and "properties" in node:
                node["additionalProperties"] = False
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(schema)
    return schema


class ClaudeProvider:
    name = "claude"

    def __init__(
        self,
        *,
        model_default: str,
        model_strong: str,
        effort: str = "medium",
        timeout_sec: float = 10.0,
        max_retries: int = 2,
        use_fallbacks: bool = True,
        client: Any | None = None,
    ) -> None:
        self.models: dict[str, str] = {"default": model_default, "strong": model_strong}
        self.effort = effort
        self.use_fallbacks = use_fallbacks
        self._client = client or anthropic.AsyncAnthropic(
            timeout=timeout_sec, max_retries=max_retries
        )

    async def generate_structured(
        self,
        *,
        system: str,
        messages: list[dict],
        schema: type[T],
        tier: Tier = "default",
        max_tokens: int = 2048,
    ) -> LLMResult[T]:
        kwargs: dict[str, Any] = {
            "model": self.models[tier],
            "max_tokens": max_tokens,
            "system": system,
            "messages": messages,
            "output_config": {
                "effort": self.effort,
                "format": {"type": "json_schema", "schema": strict_json_schema(schema)},
            },
            # Auto-caches the stable prefix (system prompt + earlier turns).
            "cache_control": {"type": "ephemeral"},
        }
        if self.use_fallbacks:
            kwargs["betas"] = [FALLBACK_BETA]
            kwargs["fallbacks"] = "default"

        started = time.monotonic()
        try:
            resp = await self._client.beta.messages.create(**kwargs)
        except (
            anthropic.APITimeoutError,
            anthropic.APIConnectionError,
            anthropic.RateLimitError,
            anthropic.InternalServerError,
        ) as e:
            raise LLMUnavailable(f"{type(e).__name__}: {e}") from e
        except anthropic.APIStatusError as e:
            if e.status_code >= 500:
                raise LLMUnavailable(f"status {e.status_code}: {e.message}") from e
            raise LLMError(f"status {e.status_code}: {e.message}", retryable=False) from e
        latency_ms = int((time.monotonic() - started) * 1000)

        if resp.stop_reason == "refusal":
            details = getattr(resp, "stop_details", None)
            raise LLMRefusal("model_refused", category=getattr(details, "category", None))
        if resp.stop_reason == "max_tokens":
            raise LLMInvalidOutput("max_tokens")

        text = next((b.text for b in resp.content if b.type == "text"), None)
        if not text:
            raise LLMInvalidOutput("no_text_block")
        try:
            parsed = schema.model_validate_json(text)
        except ValidationError as e:
            raise LLMInvalidOutput(f"schema_mismatch: {e.error_count()} errors") from e

        u = resp.usage
        usage = LLMUsage(
            input_tokens=u.input_tokens or 0,
            output_tokens=u.output_tokens or 0,
            cache_read_tokens=getattr(u, "cache_read_input_tokens", None) or 0,
            cache_write_tokens=getattr(u, "cache_creation_input_tokens", None) or 0,
        )
        if not pricing.known(resp.model):
            log.warning("llm.cost.unknown_model model=%s", resp.model)
        served_by_fallback = any(
            getattr(it, "type", None) == "fallback_message"
            for it in (getattr(u, "iterations", None) or [])
        )
        return LLMResult(
            parsed=parsed,
            model=resp.model,
            usage=usage,
            latency_ms=latency_ms,
            cost_usd=pricing.cost_usd(resp.model, usage),
            request_id=getattr(resp, "_request_id", None),
            served_by_fallback=served_by_fallback,
        )
