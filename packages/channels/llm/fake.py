"""Scripted LLM for tests and local dev. Queue responses (dicts, model
instances or exceptions); each call pops one. Calls are recorded."""

from __future__ import annotations

from collections import deque
from typing import Any

from pydantic import BaseModel, ValidationError

from packages.channels.llm.base import LLMInvalidOutput, LLMResult, LLMUsage, T, Tier


class FakeLLMProvider:
    name = "fake"

    def __init__(self) -> None:
        self._queue: deque[Any] = deque()
        self.calls: list[dict] = []

    def queue(self, *responses: Any) -> None:
        self._queue.extend(responses)

    def clear(self) -> None:
        self._queue.clear()
        self.calls.clear()

    async def generate_structured(
        self,
        *,
        system: str,
        messages: list[dict],
        schema: type[T],
        tier: Tier = "default",
        max_tokens: int = 2048,
    ) -> LLMResult[T]:
        self.calls.append(
            {"system": system, "messages": messages, "schema": schema.__name__, "tier": tier}
        )
        if not self._queue:
            raise LLMInvalidOutput("fake_llm_no_scripted_response")
        nxt = self._queue.popleft()
        if isinstance(nxt, Exception):
            raise nxt
        try:
            parsed = nxt if isinstance(nxt, BaseModel) else schema.model_validate(nxt)
        except ValidationError as e:
            raise LLMInvalidOutput(f"fake_schema_mismatch: {e.error_count()} errors") from e
        return LLMResult(parsed=parsed, model=f"fake-{tier}", usage=LLMUsage(10, 10))
