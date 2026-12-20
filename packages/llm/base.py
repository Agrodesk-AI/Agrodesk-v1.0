"""LLM provider protocol used by the Mitra agent graph."""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable

log = logging.getLogger("llm.base")

# Some models still answer with ```json ... ``` even in JSON mode.
_FENCE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL)


class LLMError(Exception):
    """Raised when the LLM call fails (timeout, rate-limit, bad response)."""


@dataclass
class LLMResult:
    """Structured output from a single LLM call."""

    data: dict[str, Any]
    model: str = ""
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
    raw: dict[str, Any] = field(default_factory=dict)
    # Which adapter produced this result; the fallback wrapper sets `primary->fallback`.
    provider: str = ""


def parse_json_object(content: str, model: str) -> dict[str, Any]:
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


@runtime_checkable
class LLMProvider(Protocol):
    """Any backend that can produce structured JSON from a prompt."""

    name: str

    async def complete_json(
        self,
        *,
        model: str,
        system: str,
        messages: list[dict[str, str]],
        schema: dict[str, Any],
    ) -> LLMResult:
        """Send a chat completion request; parse the response as JSON matching *schema*."""
        ...
