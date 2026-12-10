"""Fake LLM provider for tests — returns scripted responses."""

from __future__ import annotations

import json
from collections import deque
from typing import Any

from packages.llm.base import LLMError, LLMResult


class FakeLLMProvider:
    """Returns pre-scripted JSON dicts; raises LLMError instances from the queue."""

    name = "fake"

    def __init__(self) -> None:
        self._queue: deque[dict | LLMError] = deque()
        self.calls: list[dict] = []

    def script(self, *responses: dict | LLMError) -> None:
        """Queue one or more responses (dicts or LLMError instances)."""
        self._queue.extend(responses)

    async def complete_json(
        self,
        *,
        model: str,
        system: str,
        messages: list[dict[str, str]],
        schema: dict[str, Any],
    ) -> LLMResult:
        """Pop a scripted response or return a default greeting."""
        self.calls.append({"model": model, "system": system, "messages": messages})
        if self._queue:
            item = self._queue.popleft()
            if isinstance(item, LLMError):
                raise item
            data = item
        else:
            data = {
                "intent": "greeting",
                "reply": "Hello! How can I help you today?",
                "confidence": 0.95,
            }
        return LLMResult(
            data=data,
            tokens_in=len(json.dumps(messages)),
            tokens_out=len(json.dumps(data)),
            cost_usd=0.0,
        )
