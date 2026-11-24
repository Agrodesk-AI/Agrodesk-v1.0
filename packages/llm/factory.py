from __future__ import annotations

from app.core.config import settings
from packages.llm.base import LLMProvider
from packages.llm.fake import FakeLLMProvider

_provider: LLMProvider | None = None


def get_llm_provider() -> LLMProvider:
    global _provider
    if _provider is None:
        name = (settings.llm_provider or "fake").lower()
        if name == "fake":
            _provider = FakeLLMProvider()
        else:
            raise RuntimeError(f"unknown llm_provider: {name}")
    return _provider


def reset_llm_provider() -> None:
    global _provider
    _provider = None
