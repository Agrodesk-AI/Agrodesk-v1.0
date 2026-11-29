"""Dealer settings: staff management guards + reassignment, dealer profile."""

import pytest
from sqlalchemy import select

from app.core.db import SessionLocal
from app.models import CustomerDue, Lead, ServiceJob, Task
from app.security.tenant import set_tenant_context
from tests._helpers import future, make_dealer_and_owner, token_for


def _hdr(user_id: str, role: str, dealer_id: str) -> dict:
    return {"Authorization": f"Bearer {token_for(user_id, role, dealer_id)}"}


async def _invite(client, h, phone: str, role: str, name: str = "Staff"):
    return await client.post(
        "/v1/users", headers=h, json={"name": name, "phone": phone, "role": role}
    )


async def _world(client, n: int = 1) -> dict:
    dealer, owner, _, _ = await make_dealer_and_owner(f"D{n}", f"93{n:02d}000001")
    h = _hdr(owner, "owner", dealer)
    sales = (await _invite(client, h, f"93{n:02d}000002", "sales", "Sachin")).json()["id"]
    return {"dealer": dealer, "owner": owner, "sales": sales, "h": h}


# ------------------------------------------------------------------ staff


@pytest.mark.asyncio
async def test_list_staff_with_workload_and_tenancy(client):
    w = await _world(client, 1)
    other = await _world(client, 2)
    hs = _hdr(w["sales"], "sales", w["dealer"])
    r = await client.post(
        "/v1/leads",
        headers=w["h"],
        json={
            "name": "R",
            "phone": "9876600001",
            "source": "walk_in",
            "next_action_at": future(),
            "owner_user_id": w["sales"],
        },
    )
    assert r.status_code == 201, r.text

    staff = (await client.get("/v1/users", headers=w["h"])).json()
    assert [s["role"] for s in staff] == ["owner", "sales"]
    sales = staff[1]
    assert sales["open_leads"] == 1 and sales["pending_tasks"] == 1
    assert {s["id"] for s in staff}.isdisjoint(
        {s["id"] for s in (await client.get("/v1/users", headers=other["h"])).json()}
    )
    assert (await client.get("/v1/users", headers=hs)).status_code == 403
    r = await client.patch(f"/v1/users/{other['sales']}", headers=w["h"], json={"name": "X"})
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_invite_duplicate_phone_is_409(client):
    w = await _world(client)
    r = await _invite(client, w["h"], "9301000002", "service")  # Sachin's phone
    assert r.status_code == 409 and r.json()["detail"] == "phone_taken"
    r = await _invite(client, w["h"], "12", "service")
    assert r.json()["detail"] == "bad_phone"
    r = await _invite(client, w["h"], "9301000009", "platform_admin")
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_owner_guards(client):
    w = await _world(client)
    url = f"/v1/users/{w['owner']}"
    r = await client.patch(url, headers=w["h"], json={"active": False})
    assert r.json()["detail"] in {"last_owner", "cannot_deactivate_self"}
    r = await client.patch(url, headers=w["h"], json={"role": "sales"})
    assert r.status_code == 409 and r.json()["detail"] == "last_owner"
    assert (await client.delete(url, headers=w["h"])).status_code == 409

    # with a second owner, demotion is fine but self-deactivation still is not
    r = await client.patch(f"/v1/users/{w['sales']}", headers=w["h"], json={"role": "owner"})
    assert r.json()["role"] == "owner"
    r = await client.patch(url, headers=w["h"], json={"active": False})
    assert r.json()["detail"] == "cannot_deactivate_self"
    r = await client.patch(url, headers=w["h"], json={"role": "sales", "name": "Prakash S"})
    assert r.status_code == 200 and r.json()["role"] == "sales"


@pytest.mark.asyncio
async def test_deactivate_reassigns_open_work(client):
    w = await _world(client)
    h = w["h"]
    mech = (await _invite(client, h, "9301000003", "service", "Mahesh")).json()["id"]
    rec = (await _invite(client, h, "9301000004", "recovery", "Rahul")).json()["id"]
    await client.post(
        "/v1/leads",
        headers=h,
        json={
            "name": "A",
            "phone": "9876600011",
            "source": "walk_in",
            "next_action_at": future(),
            "owner_user_id": w["sales"],
        },
    )
    job = (
        await client.post(
            "/v1/service/jobs",
            headers=h,
            json={
                "customer": {"name": "B", "phone": "9876600012"},
                "job_type": "repair",
                "tractor_model": "Arjun 605",
                "complaint": "noise",
                "assigned_user_id": mech,
            },
        )
    ).json()
    due = (
        await client.post(
            "/v1/dues",
            headers=h,
            json={
                "customer": {"name": "C", "phone": "9876600013"},
                "kind": "parts",
                "amount": "1000",
                "due_on": "2026-01-01",
                "assigned_user_id": rec,
            },
        )
    ).json()

    # reassign target must be an active user of this dealer, not the person leaving
    r = await client.patch(
        f"/v1/users/{w['sales']}", headers=h, json={"active": False, "reassign_to": w["sales"]}
    )
    assert r.json()["detail"] == "bad_reassign_target"

    for uid, to in ((w["sales"], None), (mech, None), (rec, w["owner"])):
        body = {"active": False} | ({"reassign_to": to} if to else {})
        r = await client.patch(f"/v1/users/{uid}", headers=h, json=body)
        assert r.status_code == 200 and r.json()["active"] is False, r.text

    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
        owner = w["owner"]
        leads = (await s.scalars(select(Lead).where(Lead.dealer_id == w["dealer"]))).all()
        assert {str(x.owner_user_id) for x in leads} == {owner}
        tasks = (
            await s.scalars(
                select(Task).where(Task.status == "pending", Task.dealer_id == w["dealer"])
            )
        ).all()
        assert tasks and {str(x.user_id) for x in tasks} == {owner}
        assert str((await s.get(ServiceJob, job["id"])).assigned_user_id) == owner
        assert str((await s.get(CustomerDue, due["id"])).assigned_user_id) == owner

    staff = {s["id"]: s for s in (await client.get("/v1/users", headers=h)).json()}
    assert staff[w["sales"]]["active"] is False and staff[w["sales"]]["open_leads"] == 0
    # reactivate
    r = await client.patch(f"/v1/users/{mech}", headers=h, json={"active": True})
    assert r.json()["active"] is True


# ------------------------------------------------------------------ profile


@pytest.mark.asyncio
async def test_dealer_profile(client):
    w = await _world(client)
    h = w["h"]
    p = (await client.get("/v1/dealer/profile", headers=h)).json()
    assert p["verified"] is False and p["business_hours"]["sun"] is None

    body = {
        "brands": ["Mahindra", " mahindra ", "Swaraj", ""],
        "city": "Niphad",
        "default_language": "mr",
        "whatsapp_number": "98111 22233",
        "business_hours": {"mon": ["09:30", "19:00"], "sat": ["10:00", "14:00"], "sun": None},
    }
    r = await client.put("/v1/dealer/profile", headers=h, json=body)
    assert r.status_code == 200, r.text
    p = r.json()
    assert p["brands"] == ["Mahindra", "Swaraj"]
    assert p["whatsapp_number"] == "+919811122233"
    assert p["business_hours"]["mon"] == ["09:30", "19:00"] and p["business_hours"]["tue"] is None
    assert p["name"] == "D1"  # name is admin-only

    for bad in (
        {"business_hours": {"mon": ["19:00", "09:00"]}},
        {"business_hours": {"sun": None}},
        {"business_hours": {"funday": ["09:00", "10:00"]}},
        {"default_language": "xx"},
        {"whatsapp_number": "12"},
    ):
        r = await client.put("/v1/dealer/profile", headers=h, json=body | bad)
        assert r.status_code == 422, bad

    hs = _hdr(w["sales"], "sales", w["dealer"])
    assert (await client.get("/v1/dealer/profile", headers=hs)).status_code == 403
    assert (await client.put("/v1/dealer/profile", headers=hs, json=body)).status_code == 403
