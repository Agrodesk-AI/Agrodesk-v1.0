"""AGT-07 tracing checks. The live Claude test requires explicit opt-in."""

import json
import os
from dataclasses import replace

import httpx
import pytest
from packages.llm import get_llm_provider
from packages.observability import (
    LangfuseTracer,
    NoOpTracer,
    TraceEvent,
    get_tracer,
    reset_tracer,
)
from packages.observability.tracer import hash_customer
from sqlalchemy import select

from app.core.config import settings
from app.core.db import SessionLocal
from app.models import AgentRun
from app.security.tenant import set_tenant_context
from app.services import agent_service
from tests.test_agent import GOOD, _inbound, _setup


def _event(**overrides) -> TraceEvent:
    base = TraceEvent(
        name="riva.agent_run",
        dealer_id="11111111-1111-1111-1111-111111111111",
        customer_id="22222222-2222-2222-2222-222222222222",
        prompt_version="riva-v2",
        environment="staging",
        model="claude-haiku-5-5",
        outcome="replied",
        intent="product_question",
        tokens_in=120,
        tokens_out=40,
        cost_usd=0.001,
        latency_ms=850,
        trace=["load_context", "draft:ok:attempt1", "respond"],
    )
    return replace(base, **overrides)


async def test_langfuse_tracer_posts_ingestion_batch_with_prompt_version():
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json={"successes": [], "errors": []})

    tracer = LangfuseTracer(
        host="https://langfuse.test",
        public_key="pk-lf-test",
        secret_key="sk-lf-test",
        transport=httpx.MockTransport(handler),
    )
    await tracer.trace_agent_run(_event())

    assert len(captured) == 1
    req = captured[0]
    assert str(req.url) == "https://langfuse.test/api/public/ingestion"
    assert req.headers["authorization"].startswith("Basic ")
    payload = json.loads(req.content)
    [item] = payload["batch"]
    assert item["type"] == "trace-create"
    body = item["body"]
    assert body["userId"] == "dealer:11111111-1111-1111-1111-111111111111"
    assert body["sessionId"] == hash_customer("22222222-2222-2222-2222-222222222222")
    assert body["environment"] == "staging"
    assert body["metadata"]["prompt_version"] == "riva-v2"
    assert body["metadata"]["model"] == "claude-haiku-5-5"
    assert body["metadata"]["outcome"] == "replied"
    assert body["metadata"]["tokens_in"] == 120
    assert "prompt:riva-v2" in body["tags"]


async def test_langfuse_tracer_swallows_failures():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=request)

    tracer = LangfuseTracer(
        host="https://langfuse.test",
        public_key="pk",
        secret_key="sk",
        transport=httpx.MockTransport(handler),
    )
    await tracer.trace_agent_run(_event())  # must not raise

    bad_status = LangfuseTracer(
        host="https://langfuse.test",
        public_key="pk",
        secret_key="sk",
        transport=httpx.MockTransport(lambda _: httpx.Response(500)),
    )
    await bad_status.trace_agent_run(_event())


def test_factory_returns_noop_when_unconfigured(monkeypatch):
    reset_tracer()
    monkeypatch.setattr(settings, "langfuse_host", "")
    monkeypatch.setattr(settings, "langfuse_public_key", "")
    monkeypatch.setattr(settings, "langfuse_secret_key", "")
    assert isinstance(get_tracer(), NoOpTracer)
    reset_tracer()


def test_factory_returns_langfuse_when_configured(monkeypatch):
    reset_tracer()
    monkeypatch.setattr(settings, "tracing_enabled", True)
    monkeypatch.setattr(settings, "langfuse_host", "https://langfuse.test")
    monkeypatch.setattr(settings, "langfuse_public_key", "pk")
    monkeypatch.setattr(settings, "langfuse_secret_key", "sk")
    assert isinstance(get_tracer(), LangfuseTracer)
    reset_tracer()


@pytest.mark.asyncio
async def test_agent_run_emits_trace_with_prompt_version(client, monkeypatch):
    events: list[TraceEvent] = []

    class RecordingTracer:
        name = "recording"

        async def trace_agent_run(self, event: TraceEvent) -> None:
            events.append(event)

    monkeypatch.setattr(agent_service, "get_tracer", lambda: RecordingTracer())
    await _setup("TraceCo", "9006000091")
    get_llm_provider().script(GOOD)
    mid = await _inbound(client, "I want a 50 HP tractor", msg_id="trace-m1")

    res = await agent_service.run_for_message(mid)
    assert res["outcome"] == "replied"
    assert len(events) == 1
    event = events[0]
    assert event.name == "riva.agent_run"
    assert event.prompt_version == "riva-v2"
    assert event.outcome == "replied"
    assert event.tokens_in > 0
    assert event.customer_id and event.dealer_id
    # No customer message text or reply body is part of the trace event.
    assert "50 HP tractor" not in repr(event)
    assert GOOD["reply"] not in repr(event)


@pytest.mark.skipif(os.getenv("AGT07_LIVE") != "1", reason="Requires a paid Claude request")
async def test_live_claude_agent_run(client):
    assert settings.llm_provider == "anthropic"
    assert settings.whatsapp_provider == "fake"
    assert settings.tracing_enabled is False
    dealer_id = await _setup("TraceCo", "9006000091")
    mid = await _inbound(client, "I want a 50 HP tractor", msg_id="trace-live")
    result = await agent_service.run_for_message(mid)
    async with SessionLocal() as session, session.begin():
        await set_tenant_context(session, dealer_id=dealer_id, is_platform_admin=False)
        runs = await session.scalars(select(AgentRun).where(AgentRun.trigger_message_id == mid))
        run = runs.one()
        assert run.prompt_version == "riva-v2"
        assert run.model in (settings.agent_model_cheap, settings.agent_model_strong)
        assert run.tokens_in > 0 and run.tokens_out > 0
        assert run.outcome == result["outcome"]
        assert run.outcome == "replied" or (
            run.outcome == "handoff" and run.reason == "low_confidence"
        )
        print(run.model, run.prompt_version, run.outcome, run.tokens_in, run.tokens_out)
