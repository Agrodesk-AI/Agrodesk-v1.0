"""Service job cards + dues ledger + recovery follow-ups."""

from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import select

from app.core.db import SessionLocal
from app.models import Customer, OutboxItem, ServiceJob, Task
from app.security.tenant import set_tenant_context
from app.services import service_job_service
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


async def _world(client, n: int = 1) -> dict:
    dealer, owner, _, _ = await make_dealer_and_owner(f"D{n}", f"92{n:02d}000001")
    h = _hdr(owner, "owner", dealer)
    mech = await _invite(client, h, f"92{n:02d}000002", "service", "Mechanic")
    rec = await _invite(client, h, f"92{n:02d}000003", "recovery", "Recovery")
    sales = await _invite(client, h, f"92{n:02d}000004", "sales", "Sales")
    return {
        "dealer": dealer,
        "owner": owner,
        "mech": mech,
        "rec": rec,
        "sales": sales,
        "h": h,
        "hm": _hdr(mech, "service", dealer),
        "hr": _hdr(rec, "recovery", dealer),
        "hs": _hdr(sales, "sales", dealer),
    }


def _job_body(**kw) -> dict:
    body = {
        "customer": {"name": "Ramesh Pawar", "phone": "9876511111"},
        "job_type": "paid_service",
        "tractor_model": "Mahindra 575 DI",
        "registration_no": "mh15 ab 1234",
        "hour_meter": 1250,
        "complaint": "Oil leak near PTO",
        "estimate_amount": "4500",
    }
    body.update(kw)
    return body


async def _job(client, h, **kw) -> dict:
    r = await client.post("/v1/service/jobs", headers=h, json=_job_body(**kw))
    assert r.status_code == 201, r.text
    return r.json()


async def _move(client, h, job_id, to, **kw):
    return await client.post(
        f"/v1/service/jobs/{job_id}/transition", headers=h, json={"to_status": to, **kw}
    )


async def _tasks(**where) -> list[Task]:
    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
        q = select(Task)
        for k, v in where.items():
            q = q.where(getattr(Task, k) == v)
        return list((await s.scalars(q.order_by(Task.created_at))).all())


# ------------------------------------------------------------------ jobs


@pytest.mark.asyncio
async def test_job_lifecycle_and_numbering(client):
    w = await _world(client)
    a = await _job(client, w["hm"])
    b = await _job(client, w["h"], customer={"name": "Other", "phone": "9876522222"})
    assert (a["job_no"], b["job_no"]) == (1, 2)
    assert a["status"] == "open" and a["registration_no"] == "MH15 AB 1234"
    assert a["assigned_user_id"] == w["mech"]  # defaults to creator

    # same phone reuses the customer
    c = await _job(client, w["hm"], customer={"name": "R. Pawar", "phone": "+919876511111"})
    assert c["customer_id"] == a["customer_id"]

    assert (await _move(client, w["hm"], a["id"], "ready")).status_code == 409  # skip
    assert (await _move(client, w["hm"], a["id"], "in_progress")).status_code == 200
    r = await _move(client, w["hm"], a["id"], "ready", work_done="Seal replaced")
    assert r.json()["status"] == "ready" and r.json()["ready_at"]
    # rework
    r = await _move(client, w["hm"], a["id"], "in_progress")
    assert r.json()["ready_at"] is None
    await _move(client, w["hm"], a["id"], "ready")
    r = await _move(client, w["hm"], a["id"], "delivered")
    assert r.status_code == 422 and r.json()["detail"] == "final_amount_required"
    r = await _move(client, w["hm"], a["id"], "delivered", final_amount="4200")
    assert r.status_code == 200
    j = r.json()
    assert j["status"] == "delivered" and j["amount_paid"] == "4200.00" and j["due_id"] is None
    assert (await _move(client, w["hm"], a["id"], "in_progress")).status_code == 409

    r = await _move(client, w["hm"], b["id"], "cancelled")
    assert r.status_code == 422
    r = await _move(client, w["hm"], b["id"], "cancelled", cancelled_reason="Customer went away")
    assert r.json()["status"] == "cancelled"

    board = (await client.get("/v1/service/jobs", headers=w["hm"])).json()
    assert [x["job_no"] for x in board] == [3]
    delivered = (await client.get("/v1/service/jobs?view=delivered", headers=w["h"])).json()
    assert [x["job_no"] for x in delivered] == [1]


@pytest.mark.asyncio
async def test_job_roles_and_tenancy(client):
    w = await _world(client, 1)
    other = await _world(client, 2)
    job = await _job(client, w["hm"])

    assert (await client.get("/v1/service/jobs", headers=w["hs"])).status_code == 403
    assert (await client.get("/v1/service/jobs", headers=w["hr"])).status_code == 403
    r = await client.get(f"/v1/service/jobs/{job['id']}", headers=other["h"])
    assert r.status_code == 404
    r = await _move(client, other["h"], job["id"], "in_progress")
    assert r.status_code == 404
    # cannot assign to a sales user, or to another dealer's mechanic
    r = await client.patch(
        f"/v1/service/jobs/{job['id']}", headers=w["h"], json={"assigned_user_id": w["sales"]}
    )
    assert r.status_code == 422
    r = await client.patch(
        f"/v1/service/jobs/{job['id']}", headers=w["h"], json={"assigned_user_id": other["mech"]}
    )
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_delivery_with_balance_creates_due_and_reminder(client):
    w = await _world(client)
    job = await _job(client, w["hm"])
    await _move(client, w["hm"], job["id"], "in_progress")
    await _move(client, w["hm"], job["id"], "ready")
    next_on = (today_ist() + timedelta(days=90)).isoformat()

    r = await _move(
        client, w["hm"], job["id"], "delivered", final_amount="5000", amount_paid="6000"
    )
    assert r.json()["detail"] == "paid_exceeds_bill"
    r = await _move(
        client,
        w["hm"],
        job["id"],
        "delivered",
        final_amount="5000",
        amount_paid="2000",
        next_service_due_on=today_ist().isoformat(),
    )
    assert r.json()["detail"] == "next_service_must_be_future"
    r = await _move(
        client,
        w["hm"],
        job["id"],
        "delivered",
        final_amount="5000",
        amount_paid="2000",
        next_service_due_on=next_on,
    )
    assert r.status_code == 200, r.text
    due_id = r.json()["due_id"]
    assert due_id

    due = (await client.get(f"/v1/dues/{due_id}", headers=w["hr"])).json()
    assert due["kind"] == "service_bill" and due["balance"] == "3000.00"
    assert due["assigned_user_id"] == w["rec"]  # recovery person preferred over owner
    assert due["description"].startswith("Job #1")

    follow = await _tasks(due_id=due_id)
    assert len(follow) == 1 and follow[0].type == "dues_followup"
    assert follow[0].user_id.hex == w["rec"].replace("-", "")
    reminder = await _tasks(service_job_id=job["id"])
    assert len(reminder) == 1 and reminder[0].type == "service_reminder"
    assert reminder[0].due_at.date() >= today_ist() + timedelta(days=86)


# ------------------------------------------------------------------ dues


async def _due(client, h, **kw) -> dict:
    body = {
        "customer": {"name": "Sunil Gaikwad", "phone": "9876533333"},
        "kind": "tractor_balance",
        "amount": "150000",
        "due_on": (today_ist() - timedelta(days=40)).isoformat(),
        "description": "Arjun 605 balance after loan",
    }
    body.update(kw)
    r = await client.post("/v1/dues", headers=h, json=body)
    assert r.status_code == 201, r.text
    return r.json()


@pytest.mark.asyncio
async def test_payments_settle_and_guard_balance(client):
    w = await _world(client)
    due = await _due(client, w["h"], amount="10000")
    assert due["bucket"] == "31_60" and due["days_overdue"] == 40
    url = f"/v1/dues/{due['id']}/payments"

    r = await client.post(url, headers=w["hr"], json={"amount": "12000", "mode": "cash"})
    assert r.json()["detail"] == "payment_exceeds_balance"
    future = (today_ist() + timedelta(days=1)).isoformat()
    r = await client.post(
        url, headers=w["hr"], json={"amount": "100", "mode": "cash", "received_on": future}
    )
    assert r.json()["detail"] == "payment_in_future"

    r = await client.post(
        url, headers=w["hr"], json={"amount": "4000", "mode": "upi", "reference": "UTR123"}
    )
    assert r.status_code == 201
    assert r.json()["balance"] == "6000.00" and r.json()["status"] == "open"
    assert r.json()["payments"][0]["recorded_by_name"] == "Recovery"

    r = await client.post(url, headers=w["hr"], json={"amount": "6000", "mode": "cash"})
    d = r.json()
    assert d["status"] == "settled" and d["balance"] == "0.00" and d["closed_at"]
    assert len(d["payments"]) == 2
    assert all(t.status == "skipped" for t in await _tasks(due_id=due["id"]))
    r = await client.post(url, headers=w["hr"], json={"amount": "1", "mode": "cash"})
    assert r.status_code == 409


@pytest.mark.asyncio
async def test_write_off_owner_only(client):
    w = await _world(client)
    due = await _due(client, w["hr"])
    url = f"/v1/dues/{due['id']}/write-off"
    assert (await client.post(url, headers=w["hr"], json={"reason": "Bad debt"})).status_code == 403
    r = await client.post(url, headers=w["h"], json={"reason": "Customer passed away"})
    assert r.json()["status"] == "written_off"
    assert all(t.status == "skipped" for t in await _tasks(due_id=due["id"]))


@pytest.mark.asyncio
async def test_dues_roles_tenancy_and_summary(client):
    w = await _world(client, 1)
    other = await _world(client, 2)
    a = await _due(
        client, w["h"], amount="1000", due_on=(today_ist() + timedelta(days=5)).isoformat()
    )
    await _due(client, w["h"], amount="2000", due_on=(today_ist() - timedelta(days=10)).isoformat())
    await _due(
        client, w["h"], amount="3000", due_on=(today_ist() - timedelta(days=100)).isoformat()
    )
    await client.post(
        f"/v1/dues/{a['id']}/payments", headers=w["h"], json={"amount": "250", "mode": "cash"}
    )

    assert (await client.get("/v1/dues", headers=w["hs"])).status_code == 403
    assert (await client.get("/v1/dues", headers=w["hm"])).status_code == 403
    assert (await client.get(f"/v1/dues/{a['id']}", headers=other["h"])).status_code == 404
    assert (await client.get("/v1/dues", headers=other["h"])).json() == []

    s = (await client.get("/v1/dues/summary", headers=w["hr"])).json()
    assert s["open_count"] == 3
    assert s["outstanding"] == "5750.00"
    assert s["overdue"] == "5000.00"
    assert s["collected_this_month"] == "250.00"
    b = {x["bucket"]: (x["count"], x["balance"]) for x in s["buckets"]}
    assert b["not_due"] == (1, "750.00") and b["0_30"] == (1, "2000.00")
    assert b["90_plus"] == (1, "3000.00") and b["31_60"] == (0, "0.00")

    mine = (await client.get("/v1/dues?mine=true", headers=w["hr"])).json()
    assert len(mine) == 3  # recovery person gets them by default
    old = (await client.get("/v1/dues?bucket=90_plus", headers=w["hr"])).json()
    assert [x["amount"] for x in old] == ["3000.00"]


@pytest.mark.asyncio
async def test_recovery_followup_outcomes(client):
    w = await _world(client)
    due = await _due(client, w["h"])
    [task] = await _tasks(due_id=due["id"])
    url = f"/v1/tasks/{task.id}/outcome"

    # lead outcomes are not valid on a dues task
    r = await client.post(url, headers=w["hr"], json={"outcome": "interested"})
    assert r.status_code == 422
    # promise needs a date
    r = await client.post(url, headers=w["hr"], json={"outcome": "promised_to_pay"})
    assert r.status_code == 422
    promise = (datetime.now(UTC) + timedelta(days=4)).replace(microsecond=0)
    r = await client.post(
        url,
        headers=w["hr"],
        json={"outcome": "promised_to_pay", "next_action_at": promise.isoformat()},
    )
    assert r.status_code == 200, r.text
    d = (await client.get(f"/v1/dues/{due['id']}", headers=w["hr"])).json()
    assert d["promised_on"] and d["last_contact_at"]
    tasks = await _tasks(due_id=due["id"])
    assert [t.status for t in tasks] == ["done", "pending"]
    assert tasks[1].due_at == promise
    # a closed task cannot be marked again
    r = await client.post(url, headers=w["hr"], json={"outcome": "not_picked"})
    assert r.status_code == 409

    # dispute hands the next follow-up to the owner
    r = await client.post(
        f"/v1/tasks/{tasks[1].id}/outcome", headers=w["hr"], json={"outcome": "dispute"}
    )
    assert r.status_code == 200
    tasks = await _tasks(due_id=due["id"], status="pending")
    assert len(tasks) == 1 and str(tasks[0].user_id) == w["owner"]
    d = (await client.get(f"/v1/dues/{due['id']}", headers=w["h"])).json()
    assert d["disputed"] is True

    s = (
        await client.get(f"/v1/tasks/{tasks[0].id}/suggest?outcome=refused", headers=w["h"])
    ).json()
    assert s["next_action_at"] is not None
    # today list for the recovery user shows only their own tasks
    today = (await client.get("/v1/tasks/today", headers=w["hr"])).json()
    assert all(t["user_id"] == w["rec"] for t in today)


@pytest.mark.asyncio
async def test_reassign_moves_pending_followup(client):
    w = await _world(client)
    due = await _due(client, w["h"])
    r = await client.patch(
        f"/v1/dues/{due['id']}", headers=w["h"], json={"assigned_user_id": w["owner"]}
    )
    assert r.json()["assigned_user_id"] == w["owner"]
    [t] = await _tasks(due_id=due["id"], status="pending")
    assert str(t.user_id) == w["owner"]
    r = await client.patch(
        f"/v1/dues/{due['id']}", headers=w["h"], json={"assigned_user_id": w["mech"]}
    )
    assert r.status_code == 422  # service role cannot own dues


# ------------------------------------------------------------------ reminders


async def _delivered_job(client, w, phone: str, *, consent: bool) -> dict:
    job = await _job(client, w["hm"], customer={"name": "Vijay", "phone": phone})
    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
        (await s.get(Customer, job["customer_id"])).consent_whatsapp = consent
    for to in ("in_progress", "ready"):
        await _move(client, w["hm"], job["id"], to)
    r = await _move(
        client,
        w["hm"],
        job["id"],
        "delivered",
        final_amount="1000",
        next_service_due_on=(today_ist() + timedelta(days=2)).isoformat(),
    )
    assert r.status_code == 200, r.text
    return r.json()


@pytest.mark.asyncio
async def test_service_reminder_sweep_needs_consent_and_runs_once(client):
    w = await _world(client)
    yes = await _delivered_job(client, w, "9876544441", consent=True)
    no = await _delivered_job(client, w, "9876544442", consent=False)
    # a job due further out is not reminded yet
    far = await _job(client, w["hm"], customer={"name": "Far", "phone": "9876544443"})
    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
        j = await s.get(ServiceJob, far["id"])
        j.status, j.final_amount = "delivered", 0
        j.delivered_at = datetime.now(UTC)
        j.next_service_due_on = date.today() + timedelta(days=30)

    out = await service_job_service.send_service_reminders()
    assert out == {"status": "done", "queued": 1, "no_consent": 1}
    assert (await service_job_service.send_service_reminders())["queued"] == 0

    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
        rows = (await s.scalars(select(OutboxItem))).all()
        assert len(rows) == 1
        assert str(rows[0].customer_id) == yes["customer_id"]
        assert rows[0].payload["template_name"] == "service_due_reminder_v1"
        assert rows[0].payload["template_vars"]["2"] == "Mahindra 575 DI"
        assert (await s.get(ServiceJob, no["id"])).reminder_sent_at is not None
        assert (await s.get(ServiceJob, far["id"])).reminder_sent_at is None


# ------------------------------------------------------------------ job card WhatsApp share


@pytest.mark.asyncio
async def test_share_job_card_via_whatsapp(client):
    w = await _world(client)
    job = await _job(client, w["hm"])

    # Give customer WhatsApp consent so outside-window template works.
    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
        cust = await s.get(Customer, job["customer_id"])
        cust.consent_whatsapp = True

    # Share while job open — should work (staff may send estimate).
    r = await client.post(
        f"/v1/service/jobs/{job['id']}/share",
        headers=w["hm"],
        json={"client_key": "test-key-00000001"},
    )
    assert r.status_code == 201, r.text
    out = r.json()
    assert out["channel"] == "wa_template"  # no conversation = outside window
    assert out["outbox_id"]

    # Idempotent: same client_key returns same outbox_id.
    r2 = await client.post(
        f"/v1/service/jobs/{job['id']}/share",
        headers=w["hm"],
        json={"client_key": "test-key-00000001"},
    )
    assert r2.status_code == 201
    assert r2.json()["outbox_id"] == out["outbox_id"]

    # Different client_key = new outbox row.
    r3 = await client.post(
        f"/v1/service/jobs/{job['id']}/share",
        headers=w["hm"],
        json={"client_key": "test-key-00000002"},
    )
    assert r3.status_code == 201
    assert r3.json()["outbox_id"] != out["outbox_id"]

    # Cancelled job cannot be shared.
    await _move(client, w["hm"], job["id"], "in_progress")
    can = await client.post(
        f"/v1/service/jobs/{job['id']}/transition",
        headers=w["hm"],
        json={"to_status": "cancelled", "cancelled_reason": "Gone"},
    )
    assert can.status_code == 200
    r4 = await client.post(
        f"/v1/service/jobs/{job['id']}/share",
        headers=w["hm"],
        json={"client_key": "test-key-00000003"},
    )
    assert r4.status_code == 409 and r4.json()["detail"] == "job_cancelled"

    # Sales role cannot share (requires workshop role).
    job2 = await _job(client, w["h"])
    r5 = await client.post(
        f"/v1/service/jobs/{job2['id']}/share",
        headers=w["hs"],
        json={"client_key": "test-key-00000004"},
    )
    assert r5.status_code == 403

    # Verify outbox payload.
    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
        item = await s.get(OutboxItem, out["outbox_id"])
        assert item.kind == "wa_template"
        assert item.payload["template_name"] == "job_card_summary_v1"
        assert "#1" in item.payload["template_vars"]["2"]
