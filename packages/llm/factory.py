"""Singleton factory for the configured LLM provider."""

from __future__ import annotations

from app.core.config import settings

from packages.llm.base import LLMProvider
from packages.llm.fake import FakeLLMProvider
from packages.llm.fallback import FallbackLLMProvider
from packages.llm.openai_compatible import OpenAICompatibleProvider

_provider: LLMProvider | None = None

# Hosts that typically run without an API key (local model servers).
_LOCAL_HOSTS = ("localhost", "127.0.0.1", "0.0.0.0", "::1")
# Shipped placeholder ids; every call would 400 at the vendor.
_PLACEHOLDER_MODELS = ("mitra-cheap", "mitra-strong", "riva-cheap", "riva-strong")


def _build_openai_compatible(
    *, base_url: str, api_key: str, models: tuple[str, str]
) -> OpenAICompatibleProvider:
    """Build the real provider; refuse to start with settings that can only fail later."""
    base_url = (base_url or "").strip()
    if not base_url:
        raise RuntimeError("LLM_BASE_URL is required for llm_provider=openai_compatible")
    if not api_key and not any(h in base_url for h in _LOCAL_HOSTS):
        # A local Ollama/vLLM needs no key; a hosted endpoint without one fails on every call.
        raise RuntimeError("LLM_API_KEY is required for a remote LLM_BASE_URL")
    for model, env_name in zip(models, ("AGENT_MODEL_CHEAP", "AGENT_MODEL_STRONG")):
        if model in _PLACEHOLDER_MODELS:
            raise RuntimeError(f"{env_name} must be a real model id, not {model!r}")
    return OpenAICompatibleProvider(
        base_url=base_url,
        api_key=api_key,
        timeout=settings.llm_timeout_seconds,
        max_retries=settings.llm_max_retries,
        json_mode=settings.llm_json_mode,
        temperature=settings.llm_temperature,
        max_output_tokens=settings.llm_max_output_tokens,
        pricing=settings.llm_pricing,
    )


def _build_anthropic(*, api_key: str) -> LLMProvider:
    from packages.llm.anthropic import AnthropicLLMProvider

    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY is required for llm_provider=anthropic")
    return AnthropicLLMProvider(
        api_key=api_key,
        timeout=settings.llm_timeout_seconds,
        max_retries=settings.llm_max_retries,
        max_output_tokens=max(settings.llm_max_output_tokens, 1024),
        pricing=settings.llm_pricing,
    )


def _build_provider(
    *,
    name: str,
    base_url: str,
    api_key: str,
    models: tuple[str, str],
    label: str,
) -> LLMProvider:
    if name == "anthropic":
        return _build_anthropic(api_key=api_key)
    if name == "openai":
        from packages.llm.openai import OpenAILLMProvider

        if not api_key:
            raise RuntimeError(f"{label} requires an API key for llm_provider=openai")
        return OpenAILLMProvider(api_key=api_key)
    if name == "openai_compatible":
        return _build_openai_compatible(base_url=base_url, api_key=api_key, models=models)
    raise RuntimeError(f"unknown llm_provider: {name}")


def _build_fallback(primary: LLMProvider, primary_name: str) -> LLMProvider | None:
    if not settings.llm_fallback_enabled:
        return None
    fallback_name = (settings.llm_fallback_provider or "").strip().lower()
    if not fallback_name or fallback_name == "fake":
        return None
    if fallback_name == primary_name and not settings.llm_fallback_base_url:
        raise RuntimeError("LLM_FALLBACK_BASE_URL is required for a same-vendor fallback")
    api_key = settings.llm_fallback_api_key
    if fallback_name == "anthropic" and not api_key:
        api_key = settings.anthropic_api_key
    if fallback_name == "openai" and not api_key:
        api_key = settings.openai_api_key
    models = (
        settings.llm_fallback_model_cheap or settings.agent_model_cheap,
        settings.llm_fallback_model_strong or settings.agent_model_strong,
    )
    fallback = _build_provider(
        name=fallback_name,
        base_url=settings.llm_fallback_base_url or settings.llm_base_url,
        api_key=api_key,
        models=models,
        label="LLM_FALLBACK",
    )
    model_map: dict[str, str] = {}
    if settings.llm_fallback_model_cheap:
        model_map[settings.agent_model_cheap] = settings.llm_fallback_model_cheap
    if settings.llm_fallback_model_strong:
        model_map[settings.agent_model_strong] = settings.llm_fallback_model_strong
    return FallbackLLMProvider(primary=primary, fallback=fallback, model_map=model_map)


def get_llm_provider() -> LLMProvider:
    """Return the configured LLM provider singleton."""
    global _provider
    if _provider is None:
        name = (settings.llm_provider or "fake").lower()
        if name == "fake":
            _provider = FakeLLMProvider()
        else:
            primary = _build_provider(
                name=name,
                base_url=settings.llm_base_url,
                api_key={
                    "anthropic": settings.anthropic_api_key,
                    "openai": settings.openai_api_key,
                    "openai_compatible": settings.llm_api_key,
                }.get(name, ""),
                models=(settings.agent_model_cheap, settings.agent_model_strong),
                label="LLM",
            )
            _provider = _build_fallback(primary, name) or primary
    return _provider


def reset_llm_provider() -> None:
    """Reset singleton (used by tests)."""
    global _provider
    _provider = None
