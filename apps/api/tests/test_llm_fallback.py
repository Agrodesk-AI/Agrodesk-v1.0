"""LLM fallback + Anthropic adapter (AGT-02). HTTP is mocked; nothing reaches a vendor."""

import json

import httpx
import pytest
from packages.llm import (
    AnthropicLLMProvider,
    FallbackLLMProvider,
    LLMError,
    OpenAICompatibleProvider,
    get_llm_provider,
    is_transient,
    reset_llm_provider,
)

from app.core.config import settings

PRIMARY = "https://primary.test/v1"
FALLBACK = "https://fallback.test/v1"
SCHEMA = {"type": "object", "required": ["reply"]}


def _chat_ok(content='{"reply": "ok"}', model="cheap"):
    return httpx.Response(
        200,
        json={
            "model": model,
            "choices": [{"message": {"role": "assistant", "content": content}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5},
        },
    )


def _provider(base_url: str, handler, pricing=None) -> OpenAICompatibleProvider:
    return OpenAICompatibleProvider(
        base_url=base_url,
        api_key="sk-test",
        pricing=pricing or {},
        transport=httpx.MockTransport(handler),
        retry_delay=0,
        max_retries=1,
    )


async def _call(provider, model="cheap"):
    return await provider.complete_json(
        model=model,
        system="You are Mitra.",
        messages=[{"role": "user", "content": "Namaste"}],
        schema=SCHEMA,
    )


async def test_fallback_used_after_primary_exhausts_retries():
    primary_calls = {"n": 0}
    fallback_bodies: list[dict] = []

    def primary(_):
        primary_calls["n"] += 1
        return httpx.Response(503, text="down")

    def fallback(request):
        fallback_bodies.append(json.loads(request.content))
        return _chat_ok('{"reply": "from fallback"}', model="fb-cheap")

    llm = FallbackLLMProvider(
        primary=_provider(PRIMARY, primary),
        fallback=_provider(FALLBACK, fallback, pricing={"fb-cheap": {"in": 1.0, "out": 2.0}}),
        model_map={"cheap": "fb-cheap"},
    )
    res = await _call(llm)

    assert res.data == {"reply": "from fallback"}
    assert res.provider == "openai_compatible->openai_compatible"
    assert res.model == "fb-cheap"
    assert primary_calls["n"] == 2  # first try + one retry, then fallback
    assert fallback_bodies[0]["model"] == "fb-cheap"
    assert res.cost_usd == pytest.approx((10 * 1.0 + 5 * 2.0) / 1_000_000)


async def test_fallback_skipped_on_primary_success():
    called = {"fallback": 0}

    def fallback(_):
        called["fallback"] += 1
        return _chat_ok()

    llm = FallbackLLMProvider(
        primary=_provider(PRIMARY, lambda _: _chat_ok('{"reply": "primary"}')),
        fallback=_provider(FALLBACK, fallback),
    )
    res = await _call(llm)
    assert res.data == {"reply": "primary"}
    assert res.provider == "openai_compatible"
    assert called["fallback"] == 0


async def test_config_error_does_not_fall_back():
    called = {"fallback": 0}

    def fallback(_):
        called["fallback"] += 1
        return _chat_ok()

    llm = FallbackLLMProvider(
        primary=_provider(PRIMARY, lambda _: httpx.Response(401, json={"error": "bad key"})),
        fallback=_provider(FALLBACK, fallback),
    )
    with pytest.raises(LLMError, match="llm_http:401"):
        await _call(llm)
    assert called["fallback"] == 0


async def test_timeout_is_transient_and_falls_back():
    def primary(request):
        raise httpx.ReadTimeout("slow", request=request)

    llm = FallbackLLMProvider(
        primary=_provider(PRIMARY, primary),
        fallback=_provider(FALLBACK, lambda _: _chat_ok('{"reply": "recovered"}')),
    )
    res = await _call(llm)
    assert res.data == {"reply": "recovered"}


async def test_both_providers_failing_raises_combined_error():
    llm = FallbackLLMProvider(
        primary=_provider(PRIMARY, lambda _: httpx.Response(503)),
        fallback=_provider(FALLBACK, lambda _: httpx.Response(429)),
    )
    with pytest.raises(LLMError, match="llm_fallback_exhausted:primary=.*503.*fallback=.*429"):
        await _call(llm)


@pytest.mark.parametrize(
    ("code", "transient"),
    [
        ("llm_retries_exhausted:http:503", True),
        ("llm_retries_exhausted:network:ConnectError", True),
        ("llm_timeout", True),
        ("llm_http:429", True),
        ("llm_http:500", True),
        ("llm_http:400", False),
        ("llm_http:401", False),
        ("llm_http:404", False),
        ("llm_invalid_json", False),
    ],
)
def test_is_transient(code, transient):
    assert is_transient(LLMError(code)) is transient


def _anthropic_ok(text='{"reply": "haan"}', status=200, usage=None):
    return httpx.Response(
        status,
        json={
            "model": "claude-haiku-5-5",
            "content": [{"type": "text", "text": text}],
            "usage": usage or {"input_tokens": 100, "output_tokens": 50},
        },
    )


async def test_anthropic_retries_then_parses_json_and_cost():
    calls = {"n": 0}

    def handler(_):
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(429, json={"error": "rate"})
        return _anthropic_ok('```json\n{"reply": "haan"}\n```')

    llm = AnthropicLLMProvider(
        api_key="test",
        transport=httpx.MockTransport(handler),
        retry_delay=0,
        max_retries=1,
        pricing={"claude-haiku-5-5": {"in": 1.0, "out": 5.0}},
    )
    res = await llm.complete_json(
        model="claude-haiku-5-5",
        system="s",
        messages=[{"role": "user", "content": "hi"}],
        schema=SCHEMA,
    )
    assert res.data == {"reply": "haan"}
    assert res.provider == "anthropic"
    assert res.model == "claude-haiku-5-5"
    assert (res.tokens_in, res.tokens_out) == (100, 50)
    assert res.cost_usd == pytest.approx((100 * 1.0 + 50 * 5.0) / 1_000_000)
    assert calls["n"] == 2


async def test_anthropic_exhausts_retries_with_stable_code():
    llm = AnthropicLLMProvider(
        api_key="test",
        transport=httpx.MockTransport(lambda _: httpx.Response(529)),
        retry_delay=0,
        max_retries=1,
    )
    with pytest.raises(LLMError, match="llm_retries_exhausted:llm_http:529"):
        await llm.complete_json(model="claude-haiku-5-5", system="s", messages=[], schema=SCHEMA)


def test_factory_builds_fallback_with_model_map(monkeypatch):
    reset_llm_provider()
    monkeypatch.setattr(settings, "llm_provider", "openai_compatible")
    monkeypatch.setattr(settings, "llm_base_url", "http://localhost:11434/v1")
    monkeypatch.setattr(settings, "llm_api_key", "")
    monkeypatch.setattr(settings, "agent_model_cheap", "cheap")
    monkeypatch.setattr(settings, "agent_model_strong", "strong")
    monkeypatch.setattr(settings, "llm_fallback_enabled", True)
    monkeypatch.setattr(settings, "llm_fallback_provider", "anthropic")
    monkeypatch.setattr(settings, "llm_fallback_api_key", "test-key")
    monkeypatch.setattr(settings, "llm_fallback_model_cheap", "claude-haiku-5-5")
    monkeypatch.setattr(settings, "llm_fallback_model_strong", "claude-sonnet-5-5")
    provider = get_llm_provider()
    assert isinstance(provider, FallbackLLMProvider)
    assert provider._model_map == {"cheap": "claude-haiku-5-5", "strong": "claude-sonnet-5-5"}
    assert isinstance(provider._fallback, AnthropicLLMProvider)
    reset_llm_provider()


def test_factory_without_fallback_returns_primary(monkeypatch):
    reset_llm_provider()
    monkeypatch.setattr(settings, "llm_provider", "openai_compatible")
    monkeypatch.setattr(settings, "llm_base_url", "http://localhost:11434/v1")
    monkeypatch.setattr(settings, "llm_api_key", "")
    monkeypatch.setattr(settings, "agent_model_cheap", "cheap")
    monkeypatch.setattr(settings, "agent_model_strong", "strong")
    monkeypatch.setattr(settings, "llm_fallback_enabled", False)
    assert isinstance(get_llm_provider(), OpenAICompatibleProvider)
    reset_llm_provider()


def test_factory_uses_anthropic_key(monkeypatch):
    reset_llm_provider()
    monkeypatch.setattr(settings, "llm_provider", "anthropic")
    monkeypatch.setattr(settings, "llm_fallback_enabled", False)
    monkeypatch.setattr(settings, "llm_api_key", "other-provider")
    monkeypatch.setattr(settings, "anthropic_api_key", "anthropic-test")
    try:
        provider = get_llm_provider()
        assert isinstance(provider, AnthropicLLMProvider)
        assert provider._api_key == "anthropic-test"
    finally:
        reset_llm_provider()


def test_factory_anthropic_requires_key(monkeypatch):
    reset_llm_provider()
    monkeypatch.setattr(settings, "llm_provider", "anthropic")
    monkeypatch.setattr(settings, "llm_api_key", "other-provider")
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        get_llm_provider()
    reset_llm_provider()
