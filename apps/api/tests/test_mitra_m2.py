"""E8 M2 end to end on Postgres as agrodesk_app: inbound WhatsApp -> Mitra run ->
outbox reply / hand-off -> sender. LLM is the scripted Fake."""

import json

import pytest
from packages.agents.mitra import texts
from packages.channels.llm import LLMUnavailable, set_llm_provider
from packages.channels.llm.fake import FakeLLMProvider
from packages.channels.whatsapp.factory import get_provider, reset_provider
from sqlalchemy import select, text

from app.core.db import SessionLocal
from app.models import AgentRun, Lead, Message, OutboxItem, Task
from app.services import agent_service, outbox_service
from tests._helpers import make_dealer_and_owner
from tests.test_mitra_graph import draft, understanding


async def _admin(s):
    await s.execute(text("SELECT set_config('app.is_platform_admin', 'true', true)"))


async def _dealer(phone: str, wa: str) -> tuple[str, str]:
    dealer, owner, _, _ = await make_dealer_and_owner(f"Sai Tractors {phone}", phone)
    async with SessionLocal() as s, s.begin():
        await _admin(s)
        await s.execute(
            text("UPDATE dealers SET whatsapp_number=:n, agent_enabled=true WHERE id=:id"),
            {"n": wa, "id": dealer},
        )
    return dealer, owner


async def _inbound(client, msg_id: str, frm: str, to: str, body: str):
    raw = json.dumps(
        {"events": [{"type": "message", "id": msg_id, "from": frm, "to": to, "text": body}]}
    ).encode()
    r = await client.post(
        "/v1/webhooks/whatsapp",
        content=raw,
        headers={
            "X-Hub-Signature-256": get_provider().sign(raw),
            "content-type": "application/json",
        },
    )
    assert r.status_code == 200, r.text


async def _one(model, dealer):
    async with SessionLocal() as s, s.begin():
        await _admin(s)
        return (await s.scalars(select(model).where(model.dealer_id == dealer))).all()


@pytest.fixture
def llm():
    reset_provider()
    fake = FakeLLMProvider()
    set_llm_provider(fake)
    yield fake
    set_llm_provider(None)


async def test_reply_goes_to_outbox_and_facts_onto_lead(client, llm):
    dealer, _ = await _dealer("9008000001", "+919300000001")
    llm.queue(understanding(), draft())
    await _inbound(client, "m2a-1", "9876200001", "+919300000001", "Swaraj 744 kiti HP?")

    assert (await agent_service.process_pending()).get("succeeded") == 1
    [run] = await _one(AgentRun, dealer)
    assert run.status == "succeeded" and run.outcome == "replied"
    # no KB docs for this dealer -> the draft call used the strong tier
    assert run.prompt_version == "mitra-m3-v1" and run.model == "fake-strong"
    assert run.tokens_in == 20 and run.tokens_out == 20
    assert run.trace["intent"] == "product_question" and run.guard_trips == []

    [lead] = await _one(Lead, dealer)
    assert lead.qualification == {"model_interest": "Swaraj 744", "village": "Niphad"}
    assert lead.model_interest == "Swaraj 744" and lead.needs_human is False

    [row] = await _one(OutboxItem, dealer)
    assert row.kind == "wa_session" and row.idempotency_key == f"mitra:{run.id}"
    assert row.payload["body"] == draft()["reply"]
    assert row.payload["from_phone"] == "+919300000001" and row.lead_id == lead.id

    # The sender delivers it inside the 24 h window.
    await outbox_service.process_pending()
    out = [m for m in await _one(Message, dealer) if m.direction == "outbound"]
    assert len(out) == 1 and out[0].content == draft()["reply"]


async def test_price_question_hands_off_with_holding_reply(client, llm):
    dealer, owner = await _dealer("9008000002", "+919300000002")
    llm.queue(understanding(intent="price"))
    await _inbound(client, "m2b-1", "9876200002", "+919300000002", "744 cha on-road rate?")

    assert (await agent_service.process_pending()).get("handoff") == 1
    [run] = await _one(AgentRun, dealer)
    assert run.status == "handoff" and run.trace["handoff_reason"] == "price"
    [lead] = await _one(Lead, dealer)
    assert lead.needs_human is True
    assert lead.qualification["model_interest"] == "Swaraj 744"  # facts kept on hand-off too
    tasks = [t for t in await _one(Task, dealer) if t.type == "agent_handoff"]
    assert len(tasks) == 1 and str(tasks[0].user_id) == owner
    [row] = await _one(OutboxItem, dealer)
    assert row.payload["body"] == texts.holding_text("price", "mr")


async def test_llm_outage_sends_holding_text_and_tasks_owner(client, llm):
    dealer, _ = await _dealer("9008000003", "+919300000003")
    llm.queue(LLMUnavailable("timeout"))
    await _inbound(client, "m2c-1", "9876200003", "+919300000003", "Namaskar")
    await agent_service.process_pending()
    [run] = await _one(AgentRun, dealer)
    assert run.status == "handoff" and run.trace["handoff_reason"] == "llm_unavailable"
    [row] = await _one(OutboxItem, dealer)
    assert row.payload["body"] == texts.holding_text("llm_unavailable", "mr")


async def test_guard_trip_is_recorded_and_draft_never_sent(client, llm):
    dealer, _ = await _dealer("9008000004", "+919300000004")
    llm.queue(understanding(), draft(reply="Price is Rs 6,50,000 only"))
    await _inbound(client, "m2d-1", "9876200004", "+919300000004", "Sanga 744 baddal")
    await agent_service.process_pending()
    [run] = await _one(AgentRun, dealer)
    assert run.status == "handoff" and run.guard_trips[0]["rule"] == "price"
    [row] = await _one(OutboxItem, dealer)
    assert "6,50,000" not in row.payload["body"]


async def test_kb_search_is_tenant_scoped(client, llm):
    """retrieve_kb runs in the dealer's RLS context: dealer B's private
    documents never reach dealer A's prompt."""
    dealer_a, owner_a = await _dealer("9008000005", "+919300000005")
    dealer_b, _ = await _dealer("9008000006", "+919300000006")
    from app.services import kb_service

    for dealer, body in (
        (dealer_b, "Swaraj 744 special dealer B note"),
        (dealer_a, "Swaraj 744 FE has 48 HP, dealer A brochure"),
    ):
        async with SessionLocal() as s, s.begin():
            await s.execute(
                text("SELECT set_config('app.current_dealer', :d, true)"), {"d": dealer}
            )
            await kb_service.upload_document(
                s,
                dealer_id=dealer,
                title="Brochure",
                source="upload",
                language="en",
                tags=[],
                body=body,
            )
    llm.queue(understanding(search_query="Swaraj 744"), draft())
    await _inbound(client, "m2e-1", "9876200005", "+919300000005", "Swaraj 744?")
    await agent_service.process_pending()
    draft_prompt = llm.calls[1]["messages"][0]["content"]
    assert "dealer A brochure" in draft_prompt
    assert "dealer B note" not in draft_prompt
    [run] = await _one(AgentRun, dealer_a)
    assert len(run.trace["kb_chunks"]) == 1
