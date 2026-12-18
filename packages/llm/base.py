"""LLM provider protocol used by the Mitra agent graph."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable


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
