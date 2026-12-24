"""OpenAI-compatible LLM adapter. HTTP is mocked; nothing here reaches a vendor."""

import json

import httpx
import pytest
from packages.llm import LLMError, OpenAICompatibleProvider, get_llm_provider, reset_llm_provider

from app.core.config import settings

BASE = "https://llm.test/v1"

SCHEMA = {"type": "object", "required": ["reply"]}


def _provider(handler=None) -> OpenAICompatibleProvider:
    return OpenAICompatibleProvider(
        base_url=BASE,
        api_key="sk-test",
        pricing={"cheap": {"in": 2.0, "out": 8.0}},
        transport=httpx.MockTransport(handler) if handler else None,
        retry_delay=0,
    )


def _reply(content, *, model="cheap", usage=None) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "model": model,
            "choices": [{"message": {"role": "assistant", "content": content}}],
            "usage": usage or {"prompt_tokens": 100, "completion_tokens": 50},
        },
    )


async def _call(provider: OpenAICompatibleProvider, model: str = "cheap"):
    return await provider.complete_json(
        model=model,
        system="You are Mitra.",
        messages=[{"role": "user", "content": "Namaste"}],
        schema=SCHEMA,
    )


async def test_request_shape():
    requests: list[httpx.Request] = []

    def handler(request):
        requests.append(request)
        return _reply('{"reply": "Namaste!"}')

    await _call(_provider(handler))

    assert str(requests[0].url) == f"{BASE}/chat/completions"
    assert requests[0].headers["authorization"] == "Bearer sk-test"
    body = json.loads(requests[0].content)
    assert body["model"] == "cheap"
    assert body["response_format"] == {"type": "json_object"}
    assert body["messages"][0] == {"role": "system", "content": "You are Mitra."}
    assert body["messages"][1] == {"role": "user", "content": "Namaste"}


async def test_parses_json_usage_and_cost():
    res = await _call(_provider(lambda _: _reply('{"reply": "haan"}')))

    assert res.data == {"reply": "haan"}
    assert (res.tokens_in, res.tokens_out) == (100, 50)
    # 100 * 2.0 + 50 * 8.0 = 600 per 1M tokens -> 0.0006
    assert res.cost_usd == pytest.approx(0.0006)


async def test_cost_is_zero_without_pricing():
    res = await _call(_provider(lambda _: _reply('{"reply": "x"}')), model="unknown")
    assert res.cost_usd == 0.0


async def test_code_fenced_json_is_accepted():
    fenced = '```json\n{"reply": "fenced"}\n```'
    res = await _call(_provider(lambda _: _reply(fenced)))
    assert res.data == {"reply": "fenced"}


@pytest.mark.parametrize(
    ("payload", "error"),
    [
        ({"choices": []}, "llm_no_choices"),
        ({"choices": [{"message": {"content": None}}]}, "llm_empty_content"),
        ({"choices": [{"message": {"content": "not json"}}]}, "llm_invalid_json"),
        ({"choices": [{"message": {"content": "[1, 2]"}}]}, "llm_json_not_object"),
    ],
)
async def test_unusable_replies_raise(payload, error):
    with pytest.raises(LLMError, match=error):
        await _call(_provider(lambda _: httpx.Response(200, json=payload)))


async def test_retryable_status_is_retried_then_succeeds():
    calls = {"n": 0}

    def handler(_):
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(429, json={"error": "slow down"})
        return _reply('{"reply": "ok"}')

    res = await _call(_provider(handler))
    assert res.data == {"reply": "ok"}
    assert calls["n"] == 2


async def test_client_error_is_not_retried():
    calls = {"n": 0}

    def handler(_):
        calls["n"] += 1
        return httpx.Response(401, json={"error": "bad key"})

    with pytest.raises(LLMError, match="llm_http:401"):
        await _call(_provider(handler))
    assert calls["n"] == 1


async def test_network_failure_retries_then_raises():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        raise httpx.ConnectError("down", request=request)

    with pytest.raises(LLMError, match="llm_retries_exhausted:network:ConnectError"):
        await _call(_provider(handler))
    assert calls["n"] == 3  # first try + two retries


async def test_server_error_exhausts_retries():
    calls = {"n": 0}

    def handler(_):
        calls["n"] += 1
        return httpx.Response(503, text="upstream down")

    with pytest.raises(LLMError, match="llm_retries_exhausted:http:503"):
        await _call(_provider(handler))
    assert calls["n"] == 3


def test_factory_requires_base_url_and_key(monkeypatch):
    reset_llm_provider()
    monkeypatch.setattr(settings, "llm_provider", "openai_compatible")
    monkeypatch.setattr(settings, "agent_model_cheap", "cheap")
    monkeypatch.setattr(settings, "agent_model_strong", "strong")
    monkeypatch.setattr(settings, "llm_base_url", "")
    with pytest.raises(RuntimeError, match="LLM_BASE_URL"):
        get_llm_provider()

    monkeypatch.setattr(settings, "llm_base_url", BASE)
    monkeypatch.setattr(settings, "llm_api_key", "")
    with pytest.raises(RuntimeError, match="LLM_API_KEY"):
        get_llm_provider()
    reset_llm_provider()


def test_factory_rejects_placeholder_model_ids(monkeypatch):
    reset_llm_provider()
    monkeypatch.setattr(settings, "llm_provider", "openai_compatible")
    monkeypatch.setattr(settings, "llm_base_url", "http://localhost:11434/v1")
    monkeypatch.setattr(settings, "llm_api_key", "")
    monkeypatch.setattr(settings, "agent_model_cheap", "mitra-cheap")
    monkeypatch.setattr(settings, "agent_model_strong", "strong")
    with pytest.raises(RuntimeError, match="AGENT_MODEL_CHEAP"):
        get_llm_provider()
    reset_llm_provider()


def test_factory_allows_local_server_without_key(monkeypatch):
    reset_llm_provider()
    monkeypatch.setattr(settings, "llm_fallback_enabled", False)
    monkeypatch.setattr(settings, "llm_provider", "openai_compatible")
    monkeypatch.setattr(settings, "llm_base_url", "http://localhost:11434/v1")
    monkeypatch.setattr(settings, "llm_api_key", "")
    monkeypatch.setattr(settings, "agent_model_cheap", "cheap")
    monkeypatch.setattr(settings, "agent_model_strong", "strong")
    assert isinstance(get_llm_provider(), OpenAICompatibleProvider)
    reset_llm_provider()


def test_factory_defaults_to_fake(monkeypatch):
    reset_llm_provider()
    monkeypatch.setattr(settings, "llm_provider", "fake")
    assert get_llm_provider().__class__.__name__ == "FakeLLMProvider"
    reset_llm_provider()
