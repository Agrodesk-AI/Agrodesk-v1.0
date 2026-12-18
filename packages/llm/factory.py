"""Singleton factory for the configured LLM provider."""

from __future__ import annotations

from app.core.config import settings

from packages.llm.base import LLMProvider
from packages.llm.fake import FakeLLMProvider
from packages.llm.openai_compatible import OpenAICompatibleProvider

_provider: LLMProvider | None = None

# Hosts that typically run without an API key (local model servers).
_LOCAL_HOSTS = ("localhost", "127.0.0.1", "0.0.0.0", "::1")


def _openai_compatible() -> OpenAICompatibleProvider:
    """Build the real provider; refuse to start with settings that can only fail later."""
    base_url = (settings.llm_base_url or "").strip()
    if not base_url:
        raise RuntimeError(
            "LLM_BASE_URL is required for llm_provider=openai_compatible"
        )
    if not settings.llm_api_key and not any(h in base_url for h in _LOCAL_HOSTS):
        # A local Ollama/vLLM needs no key; a hosted endpoint without one fails on every call.
        raise RuntimeError("LLM_API_KEY is required for a remote LLM_BASE_URL")
    models = {"mitra-cheap": "AGENT_MODEL_CHEAP", "mitra-strong": "AGENT_MODEL_STRONG"}
    for model in (settings.agent_model_cheap, settings.agent_model_strong):
        if model in models:
            # The shipped defaults are placeholders; every call would 400 at the vendor.
            raise RuntimeError(
                f"{models[model]} must be a real model id, not {model!r}"
            )
    return OpenAICompatibleProvider(
        base_url=base_url,
        api_key=settings.llm_api_key,
        timeout=settings.llm_timeout_seconds,
        max_retries=settings.llm_max_retries,
        json_mode=settings.llm_json_mode,
        temperature=settings.llm_temperature,
        max_output_tokens=settings.llm_max_output_tokens,
        pricing=settings.llm_pricing,
    )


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
        elif name == "openai_compatible":
            _provider = _openai_compatible()
        else:
            raise RuntimeError(f"unknown llm_provider: {name}")
    return _provider


def reset_llm_provider() -> None:
    """Reset singleton (used by tests)."""
    global _provider
    _provider = None
