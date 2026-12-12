from __future__ import annotations

from app.core.config import settings
from packages.channels.llm.base import LLMProvider

_provider: LLMProvider | None = None


def get_llm_provider() -> LLMProvider:
    global _provider
    if _provider is None:
        name = (settings.llm_provider or "fake").lower()
        if name == "fake":
            from packages.channels.llm.fake import FakeLLMProvider

            _provider = FakeLLMProvider()
        elif name == "claude":
            from packages.channels.llm.claude import ClaudeProvider

            _provider = ClaudeProvider(
                model_default=settings.llm_model_default,
                model_strong=settings.llm_model_strong,
                effort=settings.llm_effort,
                timeout_sec=settings.llm_timeout_sec,
                max_retries=settings.llm_max_retries,
                use_fallbacks=settings.llm_use_fallbacks,
            )
        else:
            raise RuntimeError(f"unknown llm_provider: {name}")
    return _provider


def set_llm_provider(provider: LLMProvider | None) -> None:
    """Test helper: install a specific provider (None resets)."""
    global _provider
    _provider = provider


def reset_llm_provider() -> None:
    set_llm_provider(None)
