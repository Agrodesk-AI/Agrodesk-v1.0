"""Singleton factory for the configured LLM provider."""

from __future__ import annotations

from app.core.config import settings

from packages.llm.base import LLMProvider
from packages.llm.fake import FakeLLMProvider

_provider: LLMProvider | None = None


def get_llm_provider() -> LLMProvider:
    """Return the configured LLM provider singleton."""
    global _provider
    if _provider is None:
        name = (settings.llm_provider or "fake").lower()
        if name == "fake":
            _provider = FakeLLMProvider()
        elif name == "anthropic":
            from packages.llm.anthropic import AnthropicLLMProvider

            _provider = AnthropicLLMProvider(api_key=settings.anthropic_api_key)
        elif name == "openai":
            from packages.llm.openai import OpenAILLMProvider

            _provider = OpenAILLMProvider(api_key=settings.openai_api_key)
        else:
            raise RuntimeError(f"unknown llm_provider: {name}")
    return _provider


def reset_llm_provider() -> None:
    """Reset singleton (used by tests)."""
    global _provider
    _provider = None
