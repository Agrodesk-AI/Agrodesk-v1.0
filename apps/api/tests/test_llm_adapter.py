"""LLM adapter: Fake behaviour and the Claude provider's request/response
handling, with a stub client (no network, no API key)."""

from decimal import Decimal
from types import SimpleNamespace

import anthropic
import httpx2
import pytest
from packages.channels.llm import (
    LLMError,
    LLMInvalidOutput,
    LLMRefusal,
    LLMUnavailable,
)
from packages.channels.llm.base import LLMUsage
from packages.channels.llm.claude import FALLBACK_BETA, ClaudeProvider, strict_json_schema
from packages.channels.llm.fake import FakeLLMProvider
from packages.channels.llm.pricing import cost_usd
from pydantic import BaseModel


class Intent(BaseModel):
    intent: str
    confidence: float


class Nested(BaseModel):
    inner: Intent
    tags: list[str]


MSGS = [{"role": "user", "content": "Swaraj 744 cha rate kay?"}]


# ---------------------------------------------------------------- fake


async def test_fake_returns_scripted_and_records_calls():
    llm = FakeLLMProvider()
    llm.queue({"intent": "price", "confidence": 0.9})
    res = await llm.generate_structured(system="s", messages=MSGS, schema=Intent, tier="strong")
    assert res.parsed == Intent(intent="price", confidence=0.9)
    assert llm.calls[0]["tier"] == "strong" and llm.calls[0]["schema"] == "Intent"


async def test_fake_raises_scripted_errors_and_empty_queue():
    llm = FakeLLMProvider()
    llm.queue(LLMUnavailable("down"))
    with pytest.raises(LLMUnavailable):
        await llm.generate_structured(system="s", messages=MSGS, schema=Intent)
    with pytest.raises(LLMInvalidOutput):
        await llm.generate_structured(system="s", messages=MSGS, schema=Intent)
    llm.queue({"intent": "x"})  # missing field
    with pytest.raises(LLMInvalidOutput):
        await llm.generate_structured(system="s", messages=MSGS, schema=Intent)


# ---------------------------------------------------------------- claude


def _resp(
    text='{"intent": "price", "confidence": 0.8}',
    stop="end_turn",
    model="claude-opus-5-5",
    stop_details=None,
    iterations=None,
):
    return SimpleNamespace(
        stop_reason=stop,
        stop_details=stop_details,
        model=model,
        content=[
            SimpleNamespace(type="thinking", thinking=""),
            SimpleNamespace(type="text", text=text),
        ],
        usage=SimpleNamespace(
            input_tokens=1000,
            output_tokens=200,
            cache_read_input_tokens=500,
            cache_creation_input_tokens=None,
            iterations=iterations,
        ),
        _request_id="req_test",
    )


class StubClient:
    def __init__(self, result):
        self.result = result
        self.kwargs = None
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    async def _create(self, **kwargs):
        self.kwargs = kwargs
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def _provider(result, **kw):
    client = StubClient(result)
    p = ClaudeProvider(
        model_default="claude-opus-5-5",
        model_strong="claude-fable-5-2",
        effort="low",
        client=client,
        **kw,
    )
    return p, client


async def test_claude_success_builds_request_and_parses():
    p, client = _provider(_resp())
    res = await p.generate_structured(system="sys", messages=MSGS, schema=Intent)
    assert res.parsed.intent == "price"
    assert res.model == "claude-opus-5-5" and res.request_id == "req_test"
    assert res.usage.input_tokens == 1000 and res.usage.cache_read_tokens == 500
    # 1000*4 + 500*0.4 + 200*20 per 1M
    assert res.cost_usd == Decimal("0.008200")
    k = client.kwargs
    assert k["model"] == "claude-opus-5-5" and k["system"] == "sys" and k["messages"] == MSGS
    assert k["output_config"]["effort"] == "low"
    assert k["output_config"]["format"]["type"] == "json_schema"
    assert k["output_config"]["format"]["schema"]["additionalProperties"] is False
    assert k["betas"] == [FALLBACK_BETA] and k["fallbacks"] == "default"
    assert "thinking" not in k  # adaptive by default; disabling it is a 400 on Opus 5.5


async def test_claude_strong_tier_and_no_fallbacks():
    p, client = _provider(_resp(model="claude-fable-5-2"), use_fallbacks=False)
    await p.generate_structured(system="s", messages=MSGS, schema=Intent, tier="strong")
    assert client.kwargs["model"] == "claude-fable-5-2"
    assert "fallbacks" not in client.kwargs and "betas" not in client.kwargs


async def test_claude_flags_fallback_served():
    p, _ = _provider(
        _resp(model="claude-opus-4-8", iterations=[SimpleNamespace(type="fallback_message")])
    )
    res = await p.generate_structured(system="s", messages=MSGS, schema=Intent)
    assert res.served_by_fallback is True


async def test_claude_refusal():
    p, _ = _provider(_resp(stop="refusal", text="", stop_details=SimpleNamespace(category="cyber")))
    with pytest.raises(LLMRefusal) as ei:
        await p.generate_structured(system="s", messages=MSGS, schema=Intent)
    assert ei.value.category == "cyber" and ei.value.retryable is False


@pytest.mark.parametrize(
    "resp",
    [
        _resp(stop="max_tokens"),
        _resp(text="not json"),
        _resp(text='{"intent": "price"}'),
    ],
)
async def test_claude_invalid_output(resp):
    p, _ = _provider(resp)
    with pytest.raises(LLMInvalidOutput):
        await p.generate_structured(system="s", messages=MSGS, schema=Intent)


async def test_claude_transport_errors_map_to_unavailable():
    req = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    p, _ = _provider(anthropic.APITimeoutError(request=req))
    with pytest.raises(LLMUnavailable) as ei:
        await p.generate_structured(system="s", messages=MSGS, schema=Intent)
    assert ei.value.retryable is True

    resp500 = httpx2.Response(529, request=req)
    p, _ = _provider(anthropic.APIStatusError("overloaded", response=resp500, body=None))
    with pytest.raises(LLMUnavailable):
        await p.generate_structured(system="s", messages=MSGS, schema=Intent)


async def test_claude_client_error_not_retryable():
    req = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    resp400 = httpx2.Response(400, request=req)
    p, _ = _provider(anthropic.BadRequestError("bad", response=resp400, body=None))
    with pytest.raises(LLMError) as ei:
        await p.generate_structured(system="s", messages=MSGS, schema=Intent)
    assert not isinstance(ei.value, LLMUnavailable) and ei.value.retryable is False


def test_strict_schema_closes_nested_objects():
    s = strict_json_schema(Nested)
    assert s["additionalProperties"] is False
    assert s["$defs"]["Intent"]["additionalProperties"] is False


def test_unknown_model_costs_zero():
    assert cost_usd("some-other-model", LLMUsage(1000, 1000)) == Decimal("0")
