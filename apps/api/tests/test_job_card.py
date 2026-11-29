"""Job card line items: totals, discount, delivery bill from lines, hour-based next service,
parts suggestions, printable card, roles + tenancy."""

from datetime import date

import pytest

from app.models import CustomerDue, Task
from tests.test_agent import _fetch
from tests.test_service_dues import _job, _move, _world


async def _line(client, h, job_id, **kw):
    body = {"kind": "part", "description": "Engine oil 15W40", "qty": "6", "unit_price": "420"}
    body.update(kw)
    r = await client.post(f"/v1/service/jobs/{job_id}/lines", headers=h, json=body)
    assert r.status_code == 201, r.text
    return r.json()


@pytest.mark.asyncio
async def test_lines_totals_discount_and_edit(client):
    w = await _world(client)
    job = await _job(client, w["hm"])
    await _line(client, w["hm"], job["id"], part_no="oil-15w40")
    await _line(client, w["hm"], job["id"], description="Oil filter", qty="1", unit_price="350")
    j = await _line(
        client,
        w["hm"],
        job["id"],
        kind="labour",
        description="PTO seal labour",
        qty="1.5",
        unit_price="400",
    )

    assert [ln["description"] for ln in j["lines"]] == [
        "Engine oil 15W40",
        "Oil filter",
        "PTO seal labour",
    ]
    assert j["lines"][0]["part_no"] == "OIL-15W40" and j["lines"][0]["amount"] == "2520.00"
    assert j["totals"] == {
        "parts": "2870.00",
        "labour": "600.00",
        "other": "0.00",
        "subtotal": "3470.00",
        "discount": "0.00",
        "total": "3470.00",
    }

    r = await client.patch(
        f"/v1/service/jobs/{job['id']}", headers=w["hm"], json={"discount_amount": "270"}
    )
    assert r.status_code == 200 and r.json()["totals"]["total"] == "3200.00"
    r = await client.patch(
        f"/v1/service/jobs/{job['id']}", headers=w["hm"], json={"discount_amount": "5000"}
    )
    assert r.status_code == 422 and r.json()["detail"] == "discount_exceeds_subtotal"

    line_id = j["lines"][1]["id"]
    r = await client.patch(
        f"/v1/service/jobs/{job['id']}/lines/{line_id}", headers=w["hm"], json={"qty": "2"}
    )
    assert r.json()["totals"]["subtotal"] == "3820.00"
    r = await client.delete(f"/v1/service/jobs/{job['id']}/lines/{line_id}", headers=w["hm"])
    assert len(r.json()["lines"]) == 2 and r.json()["totals"]["total"] == "2850.00"

    r = await client.post(
        f"/v1/service/jobs/{job['id']}/lines",
        headers=w["hm"],
        json={"kind": "part", "description": "x", "qty": "0", "unit_price": "1"},
    )
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_delivery_bills_from_lines_and_creates_due(client):
    w = await _world(client)
    job = await _job(client, w["hm"])
    await _line(client, w["hm"], job["id"])  # 2520
    await _line(
        client,
        w["hm"],
        job["id"],
        kind="labour",
        description="Service labour",
        qty="1",
        unit_price="980",
    )  # 3500 total
    await _move(client, w["hm"], job["id"], "in_progress")
    await _move(client, w["hm"], job["id"], "ready")

    r = await _move(client, w["hm"], job["id"], "delivered", final_amount="3000", amount_paid="0")
    assert r.status_code == 422 and r.json()["detail"] == "final_amount_mismatch"
    r = await _move(client, w["hm"], job["id"], "delivered", amount_paid="2000")  # bill from lines
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["final_amount"] == "3500.00" and d["amount_paid"] == "2000.00"
    [due] = await _fetch(CustomerDue)
    assert str(due.amount) == "1500.00"

    # Closed job: lines frozen.
    r = await client.post(
        f"/v1/service/jobs/{job['id']}/lines",
        headers=w["hm"],
        json={"kind": "other", "description": "Wash", "qty": "1", "unit_price": "100"},
    )
    assert r.status_code == 409 and r.json()["detail"] == "job_closed"


@pytest.mark.asyncio
async def test_jobs_without_lines_keep_typed_bill(client):
    w = await _world(client)
    job = await _job(client, w["hm"])
    await _move(client, w["hm"], job["id"], "in_progress")
    await _move(client, w["hm"], job["id"], "ready")
    r = await _move(client, w["hm"], job["id"], "delivered", final_amount="4200")
    assert r.status_code == 200 and r.json()["final_amount"] == "4200.00"
    assert r.json()["lines"] == [] and r.json()["totals"] is None


@pytest.mark.asyncio
async def test_hour_based_next_service(client):
    w = await _world(client)
    job = await _job(client, w["hm"], hour_meter=1250)
    await _move(client, w["hm"], job["id"], "in_progress")
    await _move(client, w["hm"], job["id"], "ready")

    r = await _move(client, w["hm"], job["id"], "delivered", final_amount="1000", hour_meter=1240)
    assert r.status_code == 422 and r.json()["detail"] == "hour_meter_went_back"
    r = await _move(
        client, w["hm"], job["id"], "delivered", final_amount="1000", next_service_due_hours=1200
    )
    assert r.status_code == 422 and r.json()["detail"] == "next_hours_must_exceed_meter"

    r = await _move(
        client,
        w["hm"],
        job["id"],
        "delivered",
        final_amount="1000",
        hour_meter=1260,
        next_service_due_hours=1500,
    )
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["hour_meter"] == 1260 and d["next_service_due_hours"] == 1500
    # 240 h at 4 h/day -> 60 days
    due_on = date.fromisoformat(d["next_service_due_on"])
    assert 58 <= (due_on - date.fromisoformat(d["delivered_at"][:10])).days <= 61
    [task] = await _fetch(Task, type="service_reminder")
    assert task.service_job_id is not None

    # No hour meter at all -> hours target refused.
    job2 = await _job(
        client,
        w["hm"],
        hour_meter=None,
        registration_no=None,
        customer={"name": "Sunil", "phone": "9876511112"},
    )
    await _move(client, w["hm"], job2["id"], "in_progress")
    await _move(client, w["hm"], job2["id"], "ready")
    r = await _move(
        client, w["hm"], job2["id"], "delivered", final_amount="500", next_service_due_hours=300
    )
    assert r.status_code == 422 and r.json()["detail"] == "hour_meter_required"


@pytest.mark.asyncio
async def test_parts_suggestions_and_card(client):
    w = await _world(client)
    j1 = await _job(client, w["hm"])
    await _line(client, w["hm"], j1["id"], unit_price="400")
    j2 = await _job(client, w["hm"], customer={"name": "Sunil", "phone": "9876511112"})
    await _line(client, w["hm"], j2["id"], unit_price="420", part_no="OIL-1")
    await _line(
        client, w["hm"], j2["id"], description="Hydraulic filter", qty="1", unit_price="650"
    )

    r = await client.get("/v1/service/jobs/parts", headers=w["hm"])
    rows = r.json()
    assert rows[0] == {
        "kind": "part",
        "description": "Engine oil 15W40",
        "part_no": "OIL-1",
        "unit_price": "420.00",
        "uses": 2,
    }
    r = await client.get("/v1/service/jobs/parts?q=hydra", headers=w["hm"])
    assert [x["description"] for x in r.json()] == ["Hydraulic filter"]

    r = await client.get(f"/v1/service/jobs/{j2['id']}/card", headers=w["h"])
    assert r.status_code == 200, r.text
    card = r.json()
    assert card["dealer_name"] == "D1" and card["job"]["totals"]["total"] == "3170.00"
    assert card["job"]["customer_name"] == "Sunil"


@pytest.mark.asyncio
async def test_roles_and_tenancy(client):
    a = await _world(client, 1)
    b = await _world(client, 2)
    job = await _job(client, a["hm"])
    j = await _line(client, a["hm"], job["id"])
    line_id = j["lines"][0]["id"]

    assert (
        await client.post(
            f"/v1/service/jobs/{job['id']}/lines",
            headers=a["hs"],
            json={"kind": "part", "description": "x", "qty": "1", "unit_price": "1"},
        )
    ).status_code == 403
    assert (
        await client.get(f"/v1/service/jobs/{job['id']}/card", headers=a["hr"])
    ).status_code == 403
    assert (
        await client.get(f"/v1/service/jobs/{job['id']}/card", headers=b["h"])
    ).status_code == 404
    assert (
        await client.delete(f"/v1/service/jobs/{job['id']}/lines/{line_id}", headers=b["hm"])
    ).status_code == 404
    assert (await client.get("/v1/service/jobs/parts", headers=b["hm"])).json() == []
