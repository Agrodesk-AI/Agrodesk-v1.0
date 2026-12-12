"""E8 M3 on Postgres as agrodesk_app: stage/score from Mitra's facts, rolling
summary, first-reply + silent-lead sequence, after-hours hand-off tasks."""

from datetime import UTC, datetime, timedelta

import pytest
from packages.channels.llm import LLMUnavailable, set_llm_provider
from packages.channels.llm.fake import FakeLLMProvider
from packages.channels.whatsapp.factory import reset_provider
from sqlalchemy import select, text

from app.core.business_hours import IST, add_business_hours
from app.core.db import SessionLocal
from app.models import AgentRun, Conversation, Customer, Lead, LeadEvent, Message, OutboxItem, Task
from app.security.phone import normalize_phone
from app.security.tenant import set_tenant_context
from app.services import agent_service, mitra_sequence, outbox_service
from tests.test_mitra_graph import draft, understanding
from tests.test_mitra_m2 import _admin, _dealer, _inbound, _one


@pytest.fixture
def llm():
    reset_provider()
    fake = FakeLLMProvider()
    set_llm_provider(fake)
    yield fake
    set_llm_provider(None)


def _open(after: datetime) -> datetime:
    """First open moment (default hours) at or after `after`, plus a minute."""
    return add_business_hours(after, 0).astimezone(UTC) + timedelta(minutes=1)


def _sunday_noon(after: datetime) -> datetime:
    d = after.astimezone(IST)
    d = d.replace(hour=12, minute=0, second=0, microsecond=0)
    while d.weekday() != 6 or d < after:
        d += timedelta(days=1)
    return d.astimezone(UTC)


# ------------------------------------------------------------ next_step (pure)

T0 = datetime(2026, 12, 14, 5, 0, tzinfo=UTC)  # a Monday, 10:30 IST


def _step(now, **kw):
    args = {
        "first_reply_until": T0 + timedelta(hours=24),
        "anchor": T0,
        "last_activity_at": T0,
        "last_message_inbound": False,
        "any_outbound_since_anchor": True,
        "sent_since_anchor": [],
        "sent_in_window": 0,
        "eligible_first_reply": True,
    }
    args.update(kw)
    return mitra_sequence.next_step(now, **args)


def test_next_step_rules():
    h = timedelta(hours=1)
    # brand-new eligible lead, nobody has written: first reply
    assert _step(T0, any_outbound_since_anchor=False, last_activity_at=None) == "first_reply"
    assert _step(T0, any_outbound_since_anchor=False, eligible_first_reply=False) is None
    assert _step(T0 + 25 * h, any_outbound_since_anchor=False) is None  # too old
    # customer waiting for an answer: never nudge
    assert _step(T0 + 30 * h, last_message_inbound=True) is None
    # nudges after 24 h / 48 h of silence, hand-off 48 h after the second
    assert _step(T0 + 23 * h) is None
    assert _step(T0 + 24 * h) == "followup_1"
    one = {"sent_since_anchor": ["followup_1"], "sent_in_window": 1}
    assert _step(T0 + 47 * h, **one) is None
    assert _step(T0 + 48 * h, **one) == "followup_2"
    two = {"sent_since_anchor": ["first_reply", "followup_1", "followup_2"], "sent_in_window": 3}
    assert _step(T0 + 47 * h, **two) is None
    assert _step(T0 + 48 * h, **two) == "handoff"
    # 3 in the window is the cap even across episodes
    assert _step(T0 + 30 * h, sent_in_window=3) is None
    assert _step(T0 + 48 * h, sent_in_window=3) == "handoff"
    # window over: hand off if we ever nudged, else leave it
    assert _step(T0 + 121 * h, last_activity_at=T0 + 100 * h, **one) == "handoff"
    assert _step(T0 + 121 * h, last_activity_at=T0 + 100 * h) is None


# ------------------------------------------------------------ stage and score


async def test_facts_move_stage_and_score(client, llm):
    dealer, _ = await _dealer("9008100001", "+919310000001")
    facts = {"model_interest": "Swaraj 744", "purchase_timeline": "within_1_month"}
    llm.queue(understanding(facts=facts), draft())
    await _inbound(client, "m3a-1", "9876300001", "+919310000001", "Swaraj 744 ya mahinyat")
    assert (await agent_service.process_pending()).get("succeeded") == 1

    [lead] = await _one(Lead, dealer)
    assert lead.stage == "qualified" and lead.score == "hot"
    [run] = await _one(AgentRun, dealer)
    assert run.prompt_version == "mitra-m3-v1"
    assert run.trace["lead_changes"] == {"stage": "qualified", "score": "hot"}
    evs = [e for e in await _one(LeadEvent, dealer) if e.actor_type == "agent"]
    moves = [(e.payload["from"], e.payload["to"]) for e in evs if e.type == "stage_changed"]
    assert moves == [("new", "contacted"), ("contacted", "qualified")]
    assert [e.payload["kind"] for e in evs if e.type == "note"] == ["agent_scored"]


async def test_score_never_downgrades_or_touches_dead(client, llm):
    dealer, _ = await _dealer("9008100002", "+919310000002")
    llm.queue(understanding(facts={"model_interest": "Swaraj 744"}), draft())
    await _inbound(client, "m3b-1", "9876300002", "+919310000002", "Swaraj 744?")
    await agent_service.process_pending()
    [lead] = await _one(Lead, dealer)
    assert lead.stage == "contacted" and lead.score == "warm"  # no timeline yet

    async with SessionLocal() as s, s.begin():
        await _admin(s)
        (await s.get(Lead, lead.id)).score = "dead"
    llm.queue(understanding(facts={"purchase_timeline": "now"}), draft())
    await _inbound(client, "m3b-2", "9876300002", "+919310000002", "lagech pahije")
    await agent_service.process_pending()
    [lead] = await _one(Lead, dealer)
    assert lead.score == "dead" and lead.stage == "qualified"


# ------------------------------------------------------------ rolling summary


async def _add_history(dealer: str, n: int) -> None:
    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=dealer, is_platform_admin=False)
        conv = await s.scalar(select(Conversation))
        start = datetime.now(UTC) - timedelta(hours=2)
        for i in range(n):
            s.add(
                Message(
                    dealer_id=conv.dealer_id,
                    conversation_id=conv.id,
                    direction="inbound" if i % 2 == 0 else "outbound",
                    content=f"old message {i}",
                    status="delivered" if i % 2 == 0 else "sent",
                    occurred_at=start + timedelta(minutes=i),
                )
            )


async def test_long_chat_is_summarised_and_only_recent_turns_sent(client, llm):
    dealer, _ = await _dealer("9008100003", "+919310000003")
    await _inbound(client, "m3c-1", "9876300003", "+919310000003", "namaskar")
    await _add_history(dealer, 20)
    llm.queue({"summary": "Farmer from Niphad asked about Swaraj 744."}, understanding(), draft())
    assert (await agent_service.process_pending()).get("succeeded") == 1

    assert [c["schema"] for c in llm.calls] == ["Summary", "Understanding", "Draft"]
    [conv] = await _one(Conversation, dealer)
    assert conv.summary == "Farmer from Niphad asked about Swaraj 744."
    assert conv.summary_upto is not None
    understand_prompt = llm.calls[1]["messages"][0]["content"]
    assert "Farmer from Niphad" in understand_prompt
    assert "old message 0" not in understand_prompt and "namaskar" in understand_prompt
    [run] = await _one(AgentRun, dealer)
    assert run.trace["summarised"] is True and run.tokens_in == 30  # 3 calls x 10


async def test_summary_failure_falls_back_to_recent_history(client, llm):
    dealer, _ = await _dealer("9008100004", "+919310000004")
    await _inbound(client, "m3d-1", "9876300004", "+919310000004", "namaskar")
    await _add_history(dealer, 20)
    llm.queue(LLMUnavailable("overloaded"), understanding(), draft())
    assert (await agent_service.process_pending()).get("succeeded") == 1
    [conv] = await _one(Conversation, dealer)
    assert conv.summary is None and conv.summary_upto is None
    [run] = await _one(AgentRun, dealer)
    assert run.trace["summarised"] is False and run.status == "succeeded"


# ------------------------------------------------------------ sequence


async def _lead(dealer: str, owner: str, phone: str, *, source="facebook", via="manual"):
    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=dealer, is_platform_admin=False)
        c = Customer(dealer_id=dealer, name="Ramesh", phone=normalize_phone(phone), language="mr")
        s.add(c)
        await s.flush()
        lead = Lead(
            dealer_id=dealer,
            customer_id=c.id,
            source=source,
            stage="new",
            owner_user_id=owner,
            created_via=via,
            next_action_at=datetime.now(UTC) + timedelta(hours=1),
        )
        s.add(lead)
        await s.flush()
        return lead.id


async def _only(dealer: str) -> None:
    """The sequence job sweeps every enabled dealer; keep other tests' dealers out."""
    async with SessionLocal() as s, s.begin():
        await _admin(s)
        await s.execute(text("UPDATE dealers SET agent_enabled = (id = :d)"), {"d": dealer})


async def _seq(dealer):
    return sorted(
        (r for r in await _one(OutboxItem, dealer) if "seq_step" in r.payload),
        key=lambda r: r.created_at,
    )


async def test_first_reply_then_nudges_then_handoff(llm, monkeypatch):
    # The test jumps the clock in business-hour steps; a weekend in between
    # must not push it past the 5-day window.
    monkeypatch.setattr(mitra_sequence.settings, "mitra_sequence_window_days", 10)
    dealer, owner = await _dealer("9008100005", "+919310000005")
    await _only(dealer)
    lead_id = await _lead(dealer, owner, "9876300005")
    base = datetime.now(UTC)

    t1 = _open(base)
    assert await mitra_sequence.run_sequences(t1) == {"first_reply": 1}
    assert await mitra_sequence.run_sequences(t1) == {}  # not twice
    [row] = await _seq(dealer)
    assert row.kind == "wa_template" and row.payload["template_name"] == "mitra_first_reply"
    assert row.payload["template_vars"]["customer_name"] == "Ramesh"
    [lead] = await _one(Lead, dealer)
    assert lead.stage == "contacted"
    await outbox_service.process_pending()

    t2 = _open(t1 + timedelta(hours=24, minutes=5))
    assert await mitra_sequence.run_sequences(t2) == {"followup_1": 1}
    await outbox_service.process_pending()
    t3 = _open(t2 + timedelta(hours=48, minutes=10))
    assert await mitra_sequence.run_sequences(t3) == {"followup_2": 1}
    await outbox_service.process_pending()
    assert [r.payload["seq_step"] for r in await _seq(dealer)] == [
        "first_reply",
        "followup_1",
        "followup_2",
    ]

    sunday = _sunday_noon(t3 + timedelta(hours=49))
    assert await mitra_sequence.run_sequences(sunday) == {"handoff": 1}
    [lead] = await _one(Lead, dealer)
    assert lead.id == lead_id and lead.needs_human is True
    [task] = [t for t in await _one(Task, dealer) if t.type == "agent_handoff"]
    due = task.due_at.astimezone(IST)
    assert due.weekday() == 0 and (due.hour, due.minute) == (9, 0)  # next opening, Monday
    note = [e for e in await _one(LeadEvent, dealer) if e.payload.get("kind") == "agent_handoff"]
    assert note[0].payload["reason"] == "silent_lead" and note[0].payload["run_id"] is None
    # stopped: no more messages
    assert await mitra_sequence.run_sequences(sunday + timedelta(days=1)) == {}


async def test_no_first_reply_for_csv_or_unconsented_leads(llm):
    dealer, owner = await _dealer("9008100006", "+919310000006")
    await _only(dealer)
    await _lead(dealer, owner, "9876300006", via="csv")
    await _lead(dealer, owner, "9876300007", source="walk_in")
    assert await mitra_sequence.run_sequences(_open(datetime.now(UTC))) == {}
    assert await _seq(dealer) == []


async def test_messages_wait_for_business_hours(llm):
    dealer, owner = await _dealer("9008100008", "+919310000008")
    await _only(dealer)
    await _lead(dealer, owner, "9876300008")
    sunday = _sunday_noon(datetime.now(UTC))
    if sunday - datetime.now(UTC) > timedelta(hours=23):
        pytest.skip("next Sunday is past the first-reply age limit")
    assert await mitra_sequence.run_sequences(sunday) == {}


async def test_customer_reply_pauses_sequence(client, llm):
    dealer, owner = await _dealer("9008100009", "+919310000009")
    await _only(dealer)
    await _lead(dealer, owner, "9876300009")
    t1 = _open(datetime.now(UTC))
    assert await mitra_sequence.run_sequences(t1) == {"first_reply": 1}
    await outbox_service.process_pending()
    # customer answers; agent disabled so no run answers it -> last message inbound
    async with SessionLocal() as s, s.begin():
        await _admin(s)
        from app.models import Dealer

        (await s.get(Dealer, dealer)).agent_enabled = False
    await _inbound(client, "m3e-1", "9876300009", "+919310000009", "ho, sanga")
    async with SessionLocal() as s, s.begin():
        await _admin(s)
        from app.models import Dealer

        (await s.get(Dealer, dealer)).agent_enabled = True
    assert await mitra_sequence.run_sequences(_open(t1 + timedelta(hours=30))) == {}
    assert len(await _one(Lead, dealer)) == 1  # the reply landed on the same lead
