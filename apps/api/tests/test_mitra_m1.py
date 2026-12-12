"""E8 M1: inbound WhatsApp -> lead + queued Mitra run -> worker executes it.
Runs as agrodesk_app, so RLS is live."""

import json
from datetime import UTC, datetime, timedelta

import pytest
from packages.agents.mitra import PROMPT_VERSION
from packages.channels.whatsapp.factory import get_provider, reset_provider
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError

from app.core.db import SessionLocal
from app.models import AgentRun, Lead, LeadEvent, Task
from app.services import agent_service
from tests._helpers import make_dealer_and_owner


async def _admin(s):
    await s.execute(text("SELECT set_config('app.is_platform_admin', 'true', true)"))


async def _dealer(phone: str, wa: str, *, agent: bool = True) -> tuple[str, str]:
    dealer, owner, _, _ = await make_dealer_and_owner(f"D{phone}", phone)
    async with SessionLocal() as s, s.begin():
        await _admin(s)
        await s.execute(
            text("UPDATE dealers SET whatsapp_number=:n, agent_enabled=:a WHERE id=:id"),
            {"n": wa, "a": agent, "id": dealer},
        )
    return dealer, owner


async def _inbound(client, msg_id: str, frm: str, to: str, body: str = "Namaskar"):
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
    return r.json()


async def _runs(dealer: str) -> list[AgentRun]:
    async with SessionLocal() as s, s.begin():
        await _admin(s)
        return list(
            (
                await s.scalars(
                    select(AgentRun)
                    .where(AgentRun.dealer_id == dealer)
                    .order_by(AgentRun.created_at)
                )
            ).all()
        )


async def _leads(dealer: str) -> list[Lead]:
    async with SessionLocal() as s, s.begin():
        await _admin(s)
        return list((await s.scalars(select(Lead).where(Lead.dealer_id == dealer))).all())


@pytest.fixture(autouse=True)
def _fresh_provider():
    reset_provider()


async def test_inbound_creates_whatsapp_lead_with_owner_task(client):
    dealer, owner = await _dealer("9007000001", "+919200000001", agent=False)
    out = await _inbound(client, "m1-1", "9876100001", "+919200000001")
    assert out["processed"] == 1 and out["agent_runs_queued"] == 0  # agent off by default

    [lead] = await _leads(dealer)
    assert lead.source == "whatsapp" and lead.stage == "new" and lead.created_via == "whatsapp"
    assert str(lead.owner_user_id) == owner and lead.next_action_at is not None
    assert lead.needs_human is False
    async with SessionLocal() as s, s.begin():
        await _admin(s)
        ev = await s.scalar(select(LeadEvent).where(LeadEvent.lead_id == lead.id))
        assert ev.type == "created" and ev.actor_type == "system"
        task = await s.scalar(select(Task).where(Task.lead_id == lead.id))
        assert str(task.user_id) == owner and task.status == "pending"
    assert await _runs(dealer) == []


async def test_burst_of_messages_folds_into_one_queued_run(client):
    dealer, _ = await _dealer("9007000002", "+919200000002")
    a = await _inbound(client, "m2-1", "9876100002", "+919200000002", "Hi")
    b = await _inbound(client, "m2-2", "9876100002", "+919200000002", "Swaraj 744 price?")
    assert a["agent_runs_queued"] == 1 and b["agent_runs_queued"] == 1
    runs = await _runs(dealer)
    assert len(runs) == 1 and runs[0].status == "queued"
    assert len(await _leads(dealer)) == 1  # second message reuses the open lead
    async with SessionLocal() as s, s.begin():
        await _admin(s)
        last = await s.scalar(text("SELECT id FROM messages WHERE provider_message_id='m2-2'"))
    assert runs[0].trigger_message_id == last


async def test_worker_runs_graph_then_next_message_queues_new_run(client, monkeypatch):
    dealer, _ = await _dealer("9007000003", "+919200000003")
    await _inbound(client, "m3-1", "9876100003", "+919200000003")

    async def quiet_graph(state, deps):  # M1 contract only; M2 graph is tested elsewhere
        return {**state, "outcome": "noop", "trace": ["load_context", "guard_input"]}

    monkeypatch.setattr(agent_service, "run_graph", quiet_graph)
    counts = await agent_service.process_pending()
    assert counts.get("succeeded") == 1

    [run] = await _runs(dealer)
    assert run.status == "succeeded" and run.outcome == "noop" and run.attempts == 1
    assert run.prompt_version == PROMPT_VERSION
    assert run.trace["nodes"] == ["load_context", "guard_input"]
    assert run.started_at and run.finished_at and run.latency_ms is not None

    await _inbound(client, "m3-2", "9876100003", "+919200000003", "Ani?")
    runs = await _runs(dealer)
    assert [r.status for r in runs] == ["succeeded", "queued"]


async def test_graph_receives_history_and_dealer_from_state(client, monkeypatch):
    dealer, _ = await _dealer("9007000004", "+919200000004")
    await _inbound(client, "m4-1", "9876100004", "+919200000004", "Pahila")
    await _inbound(client, "m4-2", "9876100004", "+919200000004", "Dusra")
    seen = {}

    async def fake_graph(state, deps):
        seen.update(state)
        return {**state, "outcome": "noop", "trace": ["fake"]}

    monkeypatch.setattr(agent_service, "run_graph", fake_graph)
    await agent_service.process_pending()
    assert seen["dealer_id"] == dealer
    assert [t["content"] for t in seen["history"]] == ["Pahila", "Dusra"]
    assert all(t["role"] == "user" for t in seen["history"])


async def test_graph_error_hands_off_to_human(client, monkeypatch):
    dealer, owner = await _dealer("9007000005", "+919200000005")
    await _inbound(client, "m5-1", "9876100005", "+919200000005")

    async def boom(state, deps):
        raise RuntimeError("llm exploded")

    monkeypatch.setattr(agent_service, "run_graph", boom)
    counts = await agent_service.process_pending()
    assert counts.get("failed") == 1

    [run] = await _runs(dealer)
    assert run.status == "failed" and run.outcome == "handoff" and "llm exploded" in run.error
    [lead] = await _leads(dealer)
    assert lead.needs_human is True
    async with SessionLocal() as s, s.begin():
        await _admin(s)
        task = await s.scalar(
            select(Task).where(Task.lead_id == lead.id, Task.type == "agent_handoff")
        )
        assert task is not None and str(task.user_id) == owner
        note = await s.scalar(
            select(LeadEvent).where(LeadEvent.lead_id == lead.id, LeadEvent.type == "note")
        )
        assert note.payload["kind"] == "agent_handoff" and note.actor_type == "agent"

    # Lead now needs a human: further messages do not queue Mitra.
    out = await _inbound(client, "m5-2", "9876100005", "+919200000005", "Hello?")
    assert out["agent_runs_queued"] == 0


async def test_opt_out_does_not_create_lead_or_run(client):
    dealer, _ = await _dealer("9007000006", "+919200000006")
    out = await _inbound(client, "m6-1", "9876100006", "+919200000006", "STOP")
    assert out["processed"] == 1 and out["agent_runs_queued"] == 0
    assert await _leads(dealer) == [] and await _runs(dealer) == []


async def test_kill_switch_at_run_time_skips(client):
    dealer, _ = await _dealer("9007000007", "+919200000007")
    await _inbound(client, "m7-1", "9876100007", "+919200000007")
    async with SessionLocal() as s, s.begin():
        await _admin(s)
        await s.execute(text("UPDATE dealers SET agent_enabled=false WHERE id=:id"), {"id": dealer})
    counts = await agent_service.process_pending()
    assert counts.get("skipped") == 1
    [run] = await _runs(dealer)
    assert run.status == "skipped" and run.outcome == "dealer_agent_disabled"


async def test_stale_running_run_is_handed_off(client):
    dealer, _ = await _dealer("9007000008", "+919200000008")
    await _inbound(client, "m8-1", "9876100008", "+919200000008")
    async with SessionLocal() as s, s.begin():
        await _admin(s)
        await s.execute(
            text("UPDATE agent_runs SET status='running', started_at=:t WHERE dealer_id=:d"),
            {"t": datetime.now(UTC) - timedelta(minutes=30), "d": dealer},
        )
    counts = await agent_service.process_pending()
    assert counts["stale"] == 1
    [run] = await _runs(dealer)
    assert run.status == "failed" and run.error == "stale_running"
    [lead] = await _leads(dealer)
    assert lead.needs_human is True


async def test_agent_runs_are_tenant_isolated(client):
    dealer_a, _ = await _dealer("9007000009", "+919200000009")
    dealer_b, _ = await _dealer("9007000010", "+919200000010")
    await _inbound(client, "m9-1", "9876100009", "+919200000009")
    [run_a] = await _runs(dealer_a)

    async with SessionLocal() as s, s.begin():
        await s.execute(text("SELECT set_config('app.current_dealer', :d, true)"), {"d": dealer_b})
        assert await s.scalar(select(func.count()).select_from(AgentRun)) == 0
        assert await s.get(AgentRun, run_a.id) is None

    with pytest.raises(DBAPIError):  # WITH CHECK blocks writing another dealer's row
        async with SessionLocal() as s, s.begin():
            await s.execute(
                text("SELECT set_config('app.current_dealer', :d, true)"), {"d": dealer_b}
            )
            await s.execute(
                text("INSERT INTO agent_runs (dealer_id, conversation_id) VALUES (:d, :c)"),
                {"d": dealer_a, "c": run_a.conversation_id},
            )

    async with SessionLocal() as s, s.begin():
        await s.execute(text("SELECT set_config('app.current_dealer', :d, true)"), {"d": dealer_a})
        assert await s.scalar(select(func.count()).select_from(AgentRun)) == 1
