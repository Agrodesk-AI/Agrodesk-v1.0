"""Fallback LLM provider (AGT-02).

Wraps a primary provider and a fallback provider. The fallback is tried only after the
primary exhausted its own retries on a transient failure (timeout, network error,
429/5xx). Configuration and prompt errors (400/401/403/404, invalid JSON) are raised
immediately: sending the same broken request to another vendor hides the bug.

The primary model id is mapped to the fallback vendor's model id via `model_map`
(primary cheap -> fallback cheap, primary strong -> fallback strong). Costs reported by
the fallback result are priced with the fallback model id, so `agent_runs.cost_usd`
stays real.
"""

from __future__ import annotations

import logging
from typing import Any

from packages.llm.base import LLMError, LLMProvider, LLMResult

log = logging.getLogger("llm.fallback")

_TRANSIENT_PREFIXES = (
    "llm_retries_exhausted",
    "llm_timeout",
    "network:",
    "llm_http:408",
    "llm_http:409",
    "llm_http:425",
    "llm_http:429",
    "llm_http:5",  # 500, 502, 503, 504, 529
)


def is_transient(error: LLMError) -> bool:
    """True when the error says the vendor is unhealthy, not that the request is wrong."""
    code = str(error).strip().lower()
    return any(code.startswith(prefix) for prefix in _TRANSIENT_PREFIXES)


class FallbackLLMProvider:
    """Implements `LLMProvider`; tries `primary`, then `fallback` on transient errors."""

    name = "fallback"

    def __init__(
        self,
        *,
        primary: LLMProvider,
        fallback: LLMProvider,
        model_map: dict[str, str] | None = None,
    ) -> None:
        self._primary = primary
        self._fallback = fallback
        self._model_map = model_map or {}

    def _map(self, model: str) -> str:
        return self._model_map.get(model, model)

    async def complete_json(
        self,
        *,
        model: str,
        system: str,
        messages: list[dict[str, str]],
        schema: dict[str, Any],
    ) -> LLMResult:
        fallback_model = self._map(model)
        try:
            res = await self._primary.complete_json(
                model=model, system=system, messages=messages, schema=schema
            )
            if not res.provider:
                res.provider = self._primary.name
            return res
        except LLMError as primary_error:
            if not is_transient(primary_error):
                raise
            log.warning(
                "primary llm %s failed (%s); trying fallback %s",
                self._primary.name,
                primary_error,
                self._fallback.name,
            )
            try:
                res = await self._fallback.complete_json(
                    model=fallback_model, system=system, messages=messages, schema=schema
                )
            except LLMError as fallback_error:
                raise LLMError(
                    f"llm_fallback_exhausted:primary={primary_error};fallback={fallback_error}"
                ) from fallback_error
            res.provider = f"{self._primary.name}->{self._fallback.name}"
            return res
