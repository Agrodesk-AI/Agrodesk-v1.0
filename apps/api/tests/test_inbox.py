"""Mitra handoff inbox: list, thread + "why this reply", staff reply, take over / resume."""

import pytest
from packages.channels.whatsapp.factory import reset_provider
from packages.llm import get_llm_provider, reset_llm_provider
from sqlalchemy import text

from app.core.db import SessionLocal
from app.models import AgentRun, Lead, LeadEvent, OutboxItem, Task
from app.services import agent_service, outbox_service
from tests._helpers import make_dealer_and_owner, token_for
from tests.test_agent import GOOD, _admin, _fetch, _inbound

WA_A = "+919100000001"
WA_B = "+919100000002"


def _hdr(user_id: str, role: str, dealer_id: str) -> dict:
    return {"Authorization": f"Bearer {token_for(user_id, role, dealer_id)}"}


async def _world(client, n: int = 1, wa: str = WA_A) -> dict:
    reset_provider()
    reset_llm_provider()
    dealer, owner, _, _ = await make_dealer_and_owner(f"D{n}", f"95{n:02d}000001", "Asha")
    async with SessionLocal() as s, s.begin():
        await _admin(s)
        await s.execute(
            text("UPDATE dealers SET whatsapp_number=:w WHERE id=:id"), {"w": wa, "id": dealer}
        )
    h = _hdr(owner, "owner", dealer)
    users = {}
    for i, role in enumerate(("sales", "service"), start=2):
        r = await client.post(
            "/v1/users",
            headers=h,
            json={
                "name": role.title(),
                "phone": f"95{n:02d}00000{i}",
                "role": role,
            },
        )
        assert r.status_code == 201, r.text
        users[role] = r.json()["id"]
    return {
        "dealer": dealer,
        "owner": owner,
        "h": h,
        **users,
        "hs": _hdr(users["sales"], "sales", dealer),
        "hm": _hdr(users["service"], "service", dealer),
    }


async def _handoff(client, msg_id="i1", body="What is the price of 50 HP?"):
    mid = await _inbound(client, body, msg_id=msg_id, consent=True)
    assert (await agent_service.run_for_message(mid))["outcome"] == "handoff"
    [lead] = await _fetch(Lead)
    return lead


@pytest.mark.asyncio
async def test_voice_note_shows_as_a_chip_and_gets_one_request_for_text(client):
    w = await _world(client)
    mid = await _inbound(
        client, None, msg_id="i-media", media_url="wa-media:VOICE", media_kind="audio", consent=True
    )
    assert (await agent_service.run_for_message(mid))["reason"] == "media:audio"

    # The list preview says what it was, instead of looking like an empty message.
    [t] = (await client.get("/v1/inbox", headers=w["h"])).json()
    assert t["last_message"]["author"] == "customer"
    assert t["last_message"]["media_kind"] == "audio" and t["last_message"]["text"] == ""

    [lead] = await _fetch(Lead)
    th = (await client.get(f"/v1/inbox/{lead.customer_id}", headers=w["h"])).json()
    [inbound] = [i for i in th["items"] if i["kind"] == "message"]
    assert inbound["text"] == "" and inbound["media_kind"] == "audio"
    assert inbound["run"]["reason"] == "media:audio"

    # Mitra asked for text; that reply is one queued message, not a silent handoff.
    [ack] = [i for i in th["items"] if i["kind"] == "outbox"]
    assert ack["author"] == "mitra"
    assert (await outbox_service.process_pending())["sent"] == 1


@pytest.mark.asyncio
async def test_handoff_shows_in_inbox_with_why(client):
    w = await _world(client)
    lead = await _handoff(client)

    r = await client.get("/v1/inbox/summary", headers=w["h"])
    assert r.json() == {"needs_human": 1}

    r = await client.get("/v1/inbox", headers=w["hs"])
    assert r.status_code == 200, r.text
    [t] = r.json()
    assert t["needs_human"] is True and t["lead_id"] == str(lead.id)
    assert t["handoff_reason"] == "escalation_keyword"
    assert t["window_open"] is True and t["last_message"]["author"] == "customer"

    r = await client.get(f"/v1/inbox/{lead.customer_id}", headers=w["h"])
    th = r.json()
    assert th["needs_human"] is True and th["agent_enabled"] is True
    [msg] = [i for i in th["items"] if i["kind"] == "message"]
    assert msg["author"] == "customer" and msg["run"]["outcome"] == "handoff"
    assert msg["run"]["reason"] == "escalation_keyword"
    assert "guard_input:escalation_keyword" in msg["run"]["trace"]
    # The customer already got one line from Mitra, so the thread is not silent.
    [ack] = [i for i in th["items"] if i["kind"] == "outbox"]
    assert ack["author"] == "mitra" and ack["status"] == "queued"

    # Lead API exposes the flag for the lead page banner.
    r = await client.get(f"/v1/leads/{lead.id}", headers=w["h"])
    assert r.json()["needs_human"] is True


@pytest.mark.asyncio
async def test_staff_reply_queues_closes_task_and_is_idempotent(client):
    w = await _world(client)
    lead = await _handoff(client)
    [task] = await _fetch(Task, type="agent_handoff")
    assert task.status == "pending"

    body = {"body": "Namaste, I will call you in 10 minutes.", "client_key": "k-0000001"}
    r = await client.post(f"/v1/inbox/{lead.customer_id}/reply", headers=w["hs"], json=body)
    assert r.status_code == 201, r.text
    again = await client.post(f"/v1/inbox/{lead.customer_id}/reply", headers=w["hs"], json=body)
    assert again.json()["outbox_id"] == r.json()["outbox_id"]

    rows = await _fetch(OutboxItem)
    [ack] = [r for r in rows if r.idempotency_key.startswith("agent:")]
    [row] = [r for r in rows if r.idempotency_key.startswith("staff:")]
    assert row.idempotency_key == f"staff:{w['sales']}:k-0000001"
    assert row.lead_id == lead.id
    assert ack.lead_id == lead.id  # Mitra's acknowledgement went to the same lead
    [task] = await _fetch(Task, type="agent_handoff")
    assert task.status == "done"

    # Queued reply is visible before the worker runs, then lands as a sent staff message.
    th = (await client.get(f"/v1/inbox/{lead.customer_id}", headers=w["h"])).json()
    assert th["items"][-1]["kind"] == "outbox" and th["items"][-1]["status"] == "queued"
    assert (await outbox_service.process_pending())["sent"] == 2  # ack + staff reply
    th = (await client.get(f"/v1/inbox/{lead.customer_id}", headers=w["h"])).json()
    last = th["items"][-1]
    assert last["kind"] == "message" and last["author"] == "staff"
    assert last["staff_name"] == "Sales" and last["status"] == "sent"


@pytest.mark.asyncio
async def test_resume_lets_mitra_answer_and_reply_takes_over_again(client):
    w = await _world(client)
    lead = await _handoff(client)

    r = await client.post(f"/v1/inbox/{lead.customer_id}/resume-agent", headers=w["h"])
    assert r.json() == {"lead_id": str(lead.id), "needs_human": False}
    [task] = await _fetch(Task, type="agent_handoff")
    assert task.status == "skipped"
    assert (await client.get("/v1/inbox/summary", headers=w["h"])).json()["needs_human"] == 0

    get_llm_provider().script(GOOD)
    m2 = await _inbound(client, "Which 50 HP models do you have?", msg_id="i2")
    assert (await agent_service.run_for_message(m2))["outcome"] == "replied"

    # A staff reply takes the chat back; Mitra goes quiet again.
    r = await client.post(
        f"/v1/inbox/{lead.customer_id}/reply",
        headers=w["h"],
        json={"body": "I'll send photos.", "client_key": "k-0000002"},
    )
    assert r.status_code == 201
    m3 = await _inbound(client, "ok thanks", msg_id="i3")
    assert (await agent_service.run_for_message(m3)) == {
        "outcome": "skipped",
        "reason": "human_owned",
    }
    kinds = [e.payload.get("kind") for e in await _fetch(LeadEvent, type="note")]
    assert "agent_resumed" in kinds and "human_takeover" in kinds


@pytest.mark.asyncio
async def test_take_over_silences_mitra(client):
    w = await _world(client)
    get_llm_provider().script(GOOD)
    m1 = await _inbound(client, "Tell me about the 50 HP", msg_id="i4")
    assert (await agent_service.run_for_message(m1))["outcome"] == "replied"
    [lead] = await _fetch(Lead)

    assert (await client.get("/v1/inbox", headers=w["h"])).json() == []
    [t] = (await client.get("/v1/inbox?view=all", headers=w["h"])).json()
    assert t["needs_human"] is False and t["last_run"]["outcome"] == "replied"

    r = await client.post(f"/v1/inbox/{lead.customer_id}/take-over", headers=w["hs"])
    assert r.json()["needs_human"] is True
    m2 = await _inbound(client, "And the price?", msg_id="i5")
    assert (await agent_service.run_for_message(m2))["reason"] == "human_owned"
    runs = await _fetch(AgentRun)
    assert len(runs) == 2


@pytest.mark.asyncio
async def test_reply_refused_outside_window_or_opted_out(client):
    w = await _world(client)
    lead = await _handoff(client)
    url = f"/v1/inbox/{lead.customer_id}/reply"
    async with SessionLocal() as s, s.begin():
        await _admin(s)
        await s.execute(
            text("UPDATE conversations SET last_customer_message_at = now() - interval '25 hours'")
        )
    r = await client.post(url, headers=w["h"], json={"body": "hi", "client_key": "k-0000003"})
    assert r.status_code == 409 and r.json()["detail"] == "outside_session_window"
    th = (await client.get(f"/v1/inbox/{lead.customer_id}", headers=w["h"])).json()
    assert th["window_open"] is False

    async with SessionLocal() as s, s.begin():
        await _admin(s)
        await s.execute(text("UPDATE customers SET opted_out_at = now()"))
    r = await client.post(url, headers=w["h"], json={"body": "hi", "client_key": "k-0000004"})
    assert r.status_code == 409 and r.json()["detail"] == "opted_out"
    # Only the ack Mitra queued at handoff time; no staff reply was created.
    assert all(r.idempotency_key.startswith("agent:") for r in await _fetch(OutboxItem))


@pytest.mark.asyncio
async def test_roles_and_tenant_isolation(client):
    a = await _world(client, 1, WA_A)
    b = await _world(client, 2, WA_B)
    lead = await _handoff(client)

    assert (await client.get("/v1/inbox", headers=a["hm"])).status_code == 403
    assert (
        await client.post(f"/v1/inbox/{lead.customer_id}/take-over", headers=a["hm"])
    ).status_code == 403

    assert (await client.get("/v1/inbox?view=all", headers=b["h"])).json() == []
    assert (await client.get("/v1/inbox/summary", headers=b["h"])).json()["needs_human"] == 0
    assert (await client.get(f"/v1/inbox/{lead.customer_id}", headers=b["h"])).status_code == 404
    r = await client.post(
        f"/v1/inbox/{lead.customer_id}/reply",
        headers=b["h"],
        json={"body": "hi", "client_key": "k-0000005"},
    )
    assert r.status_code == 404
    assert (
        await client.post(f"/v1/inbox/{lead.customer_id}/resume-agent", headers=b["h"])
    ).status_code == 409
    [lead] = await _fetch(Lead)
    assert lead.needs_human is True
