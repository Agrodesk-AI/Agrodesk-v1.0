"""LLM adapter interface (design §3.4, DECISIONS 2026-12-10).

Agents call `generate_structured` only. The provider returns a Pydantic object
validated against the caller's schema, plus usage and cost for `agent_runs`.
Every failure is a typed LLMError so the agent can hand off to a human instead
of failing silently.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Generic, Literal, Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)

# "default" = routine replies; "strong" = complex turns / low-confidence KB hits.
# Which model each tier maps to is config (LLM_MODEL_DEFAULT / LLM_MODEL_STRONG).
Tier = Literal["default", "strong"]


class LLMError(Exception):
    """Base class. `retryable` tells the caller whether a later retry can help."""

    retryable: bool = False

    def __init__(self, message: str, *, retryable: bool | None = None) -> None:
        super().__init__(message)
        if retryable is not None:
            self.retryable = retryable


class LLMUnavailable(LLMError):
    """Timeout, connection error, rate limit or 5xx after the SDK's own retries."""

    retryable = True


class LLMRefusal(LLMError):
    """The model declined (stop_reason == 'refusal'), after any server-side fallback."""

    def __init__(self, message: str, *, category: str | None = None) -> None:
        super().__init__(message, retryable=False)
        self.category = category


class LLMInvalidOutput(LLMError):
    """Output missing, truncated (max_tokens) or not valid against the schema."""


@dataclass
class LLMUsage:
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0


@dataclass
class LLMResult(Generic[T]):  # noqa: UP046  (T is shared with the Protocol)
    parsed: T
    model: str
    usage: LLMUsage = field(default_factory=LLMUsage)
    latency_ms: int = 0
    cost_usd: Decimal = Decimal("0")
    request_id: str | None = None
    served_by_fallback: bool = False


class LLMProvider(Protocol):
    name: str

    async def generate_structured(
        self,
        *,
        system: str,
        messages: list[dict],
        schema: type[T],
        tier: Tier = "default",
        max_tokens: int = 2048,
    ) -> LLMResult[T]:
        """`messages` are plain chat turns: [{"role": "user"|"assistant", "content": str}]."""
        ...
