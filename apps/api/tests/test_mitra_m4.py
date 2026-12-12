"""E8 M4 dealer endpoints on Postgres as agrodesk_app: the WhatsApp thread on a
lead, "Why this reply?", take over / hand back, the owner's switch, metrics."""

import pytest
from packages.channels.llm import set_llm_provider
from packages.channels.llm.fake import FakeLLMProvider
from packages.channels.whatsapp.factory import reset_provider

from app.core.db import SessionLocal
from app.models import AgentRun, Lead, LeadEvent, Task, User
from app.services import agent_service, outbox_service
from tests._helpers import token_for
from tests.test_mitra_graph import draft, understanding
from tests.test_mitra_m2 import _admin, _dealer, _inbound, _one


@pytest.fixture
def llm():
    reset_provider()
    fake = FakeLLMProvider()
    set_llm_provider(fake)
    yield fake
    set_llm_provider(None)


def _hdr(user_id: str, role: str, dealer: str) -> dict:
    return {"Authorization": f"Bearer {token_for(user_id, role, dealer)}"}


async def _sales(dealer: str, phone: str) -> str:
    async with SessionLocal() as s, s.begin():
        await _admin(s)
        u = User(dealer_id=dealer, name="Sales", phone=phone, role="sales")
        s.add(u)
        await s.flush()
        return str(u.id)


async def test_thread_and_why_this_reply(client, llm):
    dealer, owner = await _dealer("9008200001", "+919320000001")
    hdr = _hdr(owner, "owner", dealer)
    llm.queue(understanding(), draft())
    await _inbound(client, "m4a-1", "9876400001", "+919320000001", "Swaraj 744 kiti HP?")
    await agent_service.process_pending()
    await outbox_service.process_pending()
    [run] = await _one(AgentRun, dealer)
    [lead] = await _one(Lead, dealer)

    r = await client.get(f"/v1/leads/{lead.id}/conversation", headers=hdr)
    assert r.status_code == 200, r.text
    body = r.json()
    assert [m["sender"] for m in body["messages"]] == ["customer", "mitra"]
    assert body["messages"][1]["agent_run_id"] == str(run.id)
    assert body["messages"][1]["content"] == draft()["reply"]
    assert body["needs_human"] is False

    r = await client.get(f"/v1/leads/{lead.id}/agent-runs", headers=hdr)
    [why] = r.json()
    assert why["id"] == str(run.id) and why["intent"] == "product_question"
    assert why["intent_confidence"] == 0.9 and why["guard_trips"] == []
    assert why["lead_changes"]["stage"] == "contacted"

    r = await client.get(f"/v1/leads/{lead.id}", headers=hdr)
    assert r.json()["needs_human"] is False
    assert r.json()["qualification"]["model_interest"] == "Swaraj 744"


async def test_take_over_stops_mitra_and_hand_back_resumes(client, llm):
    dealer, owner = await _dealer("9008200002", "+919320000002")
    sales = await _sales(dealer, "+919008200099")
    hdr = _hdr(sales, "sales", dealer)
    await _inbound(client, "m4b-1", "9876400002", "+919320000002", "namaskar")
    [lead] = await _one(Lead, dealer)

    r = await client.post(f"/v1/leads/{lead.id}/agent/take-over", headers=hdr)
    assert r.status_code == 200 and r.json()["runs_skipped"] == 1
    [run] = await _one(AgentRun, dealer)
    assert run.status == "skipped" and run.outcome == "taken_over"

    # While a person has it, new messages queue nothing.
    await _inbound(client, "m4b-2", "9876400002", "+919320000002", "kuni ahe ka?")
    assert len(await _one(AgentRun, dealer)) == 1
    r = await client.get("/v1/leads?needs_human=true", headers=hdr)
    assert [x["id"] for x in r.json()] == [str(lead.id)]

    # A hand-off task from before is closed when the lead goes back to Mitra.
    async with SessionLocal() as s, s.begin():
        await _admin(s)
        s.add(
            Task(
                dealer_id=dealer,
                lead_id=lead.id,
                user_id=owner,
                due_at=lead.created_at,
                type="agent_handoff",
            )
        )
    r = await client.post(f"/v1/leads/{lead.id}/agent/hand-back", headers=hdr)
    assert r.json() == {
        "needs_human": False,
        "runs_skipped": 0,
        "messages_cancelled": 0,
        "tasks_closed": 1,
    }
    kinds = [e.payload.get("kind") for e in await _one(LeadEvent, dealer) if e.actor_type == "user"]
    assert kinds == ["agent_paused", "agent_resumed"]
    await _inbound(client, "m4b-3", "9876400002", "+919320000002", "ho")
    assert len(await _one(AgentRun, dealer)) == 2


async def test_only_the_owner_switches_mitra_and_only_for_their_dealer(client, llm):
    dealer, owner = await _dealer("9008200003", "+919320000003")
    other, other_owner = await _dealer("9008200004", "+919320000004")
    sales = await _sales(dealer, "+919008200098")

    r = await client.put(
        "/v1/dealer/agent", json={"enabled": False}, headers=_hdr(sales, "sales", dealer)
    )
    assert r.status_code == 403
    r = await client.put(
        "/v1/dealer/agent", json={"enabled": False}, headers=_hdr(owner, "owner", dealer)
    )
    assert r.status_code == 200 and r.json() == {"enabled": False}
    r = await client.get("/v1/dealer/agent", headers=_hdr(sales, "sales", dealer))
    assert r.json() == {"enabled": False}
    r = await client.get("/v1/dealer/agent", headers=_hdr(other_owner, "owner", other))
    assert r.json() == {"enabled": True}  # the other dealer is untouched


async def test_other_dealers_lead_is_invisible(client, llm):
    dealer, owner = await _dealer("9008200005", "+919320000005")
    other, other_owner = await _dealer("9008200006", "+919320000006")
    await _inbound(client, "m4d-1", "9876400005", "+919320000005", "namaskar")
    [lead] = await _one(Lead, dealer)
    hdr = _hdr(other_owner, "owner", other)
    for path in ("conversation", "agent-runs"):
        r = await client.get(f"/v1/leads/{lead.id}/{path}", headers=hdr)
        assert r.status_code == 404
    r = await client.post(f"/v1/leads/{lead.id}/agent/take-over", headers=hdr)
    assert r.status_code == 404


async def test_metrics(client, llm):
    dealer, owner = await _dealer("9008200007", "+919320000007")
    llm.queue(understanding(), draft())
    await _inbound(client, "m4e-1", "9876400007", "+919320000007", "Swaraj 744?")
    await agent_service.process_pending()
    llm.queue(understanding(intent="price"))
    await _inbound(client, "m4e-2", "9876400008", "+919320000007", "kimmat kay?")
    await agent_service.process_pending()

    r = await client.get("/v1/dealer/agent/metrics", headers=_hdr(owner, "owner", dealer))
    m = r.json()
    assert m["runs"] == 2 and m["by_status"] == {"succeeded": 1, "handoff": 1}
    assert m["handoff_rate"] == 0.5 and m["guard_trip_rate"] == 0.0
    assert m["handoff_reasons"] == {"price": 1}
    assert m["reply_seconds_p50"] is not None and m["leads_waiting_for_human"] == 1
