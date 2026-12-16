"""Money recovery agent — scoring, strategy selection, sweep."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.core.db import SessionLocal
from app.models import CustomerDue, OutboxItem
from app.security.tenant import set_tenant_context
from app.services import recovery_service
from app.services.service_job_service import today_ist
from tests._helpers import make_dealer_and_owner, token_for


def _hdr(user_id: str, role: str, dealer_id: str) -> dict:
    return {"Authorization": f"Bearer {token_for(user_id, role, dealer_id)}"}


async def _invite(client, hdr, phone: str, role: str, name: str = "Staff") -> str:
    r = await client.post(
        "/v1/users", headers=hdr, json={"name": name, "phone": phone, "role": role}
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


async def _world(client, n: int = 7) -> dict:
    dealer, owner, _, _ = await make_dealer_and_owner(f"RecD{n}", f"92{n:02d}000001")
    h = _hdr(owner, "owner", dealer)
    rec = await _invite(client, h, f"92{n:02d}000003", "recovery", "Recovery")
    return {"dealer": dealer, "owner": owner, "rec": rec, "h": h}


async def _due(client, h, *, days_ago: int = 10, amount: str = "10000") -> dict:
    body = {
        "customer": {"name": "Test Customer", "phone": "9876500001"},
        "kind": "tractor_balance",
        "amount": amount,
        "due_on": (today_ist() - timedelta(days=days_ago)).isoformat(),
    }
    r = await client.post("/v1/dues", headers=h, json=body)
    assert r.status_code == 201, r.text
    return r.json()


# ------------------------------------------------------------------ scoring


def test_recovery_score_zero_for_fresh():
    score = recovery_service.recovery_score(0, Decimal("0"), Decimal("1000"), 0, 0)
    assert score == 0


def test_recovery_score_max_caps():
    score = recovery_service.recovery_score(180, Decimal("5000"), Decimal("5000"), 10, 10)
    assert score == 100


def test_recovery_score_mid_range():
    score = recovery_service.recovery_score(45, Decimal("5000"), Decimal("10000"), 1, 2)
    assert 20 <= score <= 60


# ------------------------------------------------------------------ strategy


def test_pick_strategy_by_bucket():
    assert recovery_service.pick_strategy("0_30") == "nudge"
    assert recovery_service.pick_strategy("31_60") == "remind"
    assert recovery_service.pick_strategy("61_90") == "escalate"
    assert recovery_service.pick_strategy("90_plus") == "flag"
    assert recovery_service.pick_strategy("not_due") is None


# ------------------------------------------------------------------ skip rules


@pytest.mark.asyncio
async def test_skip_disputed_due(client):
    w = await _world(client)
    due_data = await _due(client, w["h"], days_ago=15)
    now = datetime.now(UTC)

    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
        due = await s.get(CustomerDue, due_data["id"])
        due.disputed = True
        await s.flush()
        action = await recovery_service.process_due(s, due, now)
        assert action == "skipped"


@pytest.mark.asyncio
async def test_skip_future_promise(client):
    w = await _world(client)
    due_data = await _due(client, w["h"], days_ago=15)
    now = datetime.now(UTC)

    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
        due = await s.get(CustomerDue, due_data["id"])
        due.promised_on = today_ist() + timedelta(days=3)
        await s.flush()
        action = await recovery_service.process_due(s, due, now)
        assert action == "skipped"


@pytest.mark.asyncio
async def test_skip_recent_nudge(client):
    w = await _world(client)
    due_data = await _due(client, w["h"], days_ago=15)
    now = datetime.now(UTC)

    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
        due = await s.get(CustomerDue, due_data["id"])
        due.last_nudge_at = now - timedelta(hours=12)
        await s.flush()
        action = await recovery_service.process_due(s, due, now)
        assert action == "skipped"


# ------------------------------------------------------------------ nudge


@pytest.mark.asyncio
async def test_nudge_creates_outbox_item(client):
    w = await _world(client, 8)
    due_data = await _due(client, w["h"], days_ago=10)
    now = datetime.now(UTC)

    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
        due = await s.get(CustomerDue, due_data["id"])
        action = await recovery_service.process_due(s, due, now)
        assert action == "sent_recovery_nudge"
        assert due.nudge_count == 1
        assert due.last_nudge_at is not None

        outbox = (
            await s.scalars(
                select(OutboxItem).where(
                    OutboxItem.idempotency_key.like(f"recovery:{due.id}%")
                )
            )
        ).all()
        assert len(outbox) == 1
        assert outbox[0].payload["template_name"] == "recovery_nudge"


# ------------------------------------------------------------------ remind (31-60d)


@pytest.mark.asyncio
async def test_remind_for_31_60_bucket(client):
    w = await _world(client, 9)
    due_data = await _due(client, w["h"], days_ago=45)
    now = datetime.now(UTC)

    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
        due = await s.get(CustomerDue, due_data["id"])
        action = await recovery_service.process_due(s, due, now)
        assert action == "sent_recovery_remind"


# ------------------------------------------------------------------ escalate


@pytest.mark.asyncio
async def test_escalate_reassigns_to_owner(client):
    w = await _world(client, 10)
    due_data = await _due(client, w["h"], days_ago=75)
    now = datetime.now(UTC)

    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
        due = await s.get(CustomerDue, due_data["id"])
        action = await recovery_service.process_due(s, due, now)
        assert action == "escalated_to_owner"
        assert str(due.assigned_user_id) == w["owner"]


# ------------------------------------------------------------------ flag write-off


@pytest.mark.asyncio
async def test_flag_write_off_90_plus(client):
    w = await _world(client, 11)
    due_data = await _due(client, w["h"], days_ago=100)
    now = datetime.now(UTC)

    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
        due = await s.get(CustomerDue, due_data["id"])
        action = await recovery_service.process_due(s, due, now)
        assert action == "flagged_write_off"
        assert due.write_off_candidate is True


# ------------------------------------------------------------------ auto-escalate on nudge limit


@pytest.mark.asyncio
async def test_auto_escalate_on_nudge_limit(client):
    w = await _world(client, 12)
    due_data = await _due(client, w["h"], days_ago=10)
    now = datetime.now(UTC)

    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
        due = await s.get(CustomerDue, due_data["id"])
        # simulate hitting nudge limit for 0_30 bucket (max 2)
        due.nudge_count = 2
        due.last_nudge_at = now - timedelta(days=5)
        await s.flush()
        action = await recovery_service.process_due(s, due, now)
        assert action == "escalated_to_owner"


# ------------------------------------------------------------------ sweep job


@pytest.mark.asyncio
async def test_sweep_runs_without_error(client):
    """Smoke test: sweep runs against real DB, processes any open dues."""
    from app.jobs.recovery import _sweep

    w = await _world(client, 13)
    await _due(client, w["h"], days_ago=20)
    result = await _sweep()
    assert "total" in result
    assert result["total"] >= 1
