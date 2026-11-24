"""LLM provider interface. Real vendors (Anthropic / OpenAI / …) are swap-in classes."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


class LLMError(Exception):
    """Provider call failed (network, rate limit, unparseable response)."""


@dataclass
class LLMResult:
    data: dict
    model: str
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0


class LLMProvider(Protocol):
    async def complete_json(
        self, *, model: str, system: str, messages: list[dict], schema: dict
    ) -> LLMResult:
        """Return a JSON object matching `schema`. Raise LLMError on failure."""
        ...
