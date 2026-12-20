"""Customer support: farmer web chat, triage, parts/jobs lookup and dealer inbox (AGT-09/10)."""

import pytest

from app.services import support_triage
from tests._helpers import make_dealer_and_owner, token_for
from tests.test_farmer import _h, _login, _onboard_body, _seed_locations

FARMER_PHONE = "9876500011"
OTHER_PHONE = "9876500022"


def _hdr(user_id: str, role: str, dealer_id: str) -> dict:
    return {"Authorization": f"Bearer {token_for(user_id, role, dealer_id)}"}


async def _farmer(client, phone: str = FARMER_PHONE) -> dict:
    account = await _login(client, phone)
    response = await client.post(
        "/v1/farmer/onboard",
        json=_onboard_body(tehsil_id=904101, village_id=None),
        headers=_h(account),
    )
    assert response.status_code == 201, response.text
    return _h(response.json())


async def _invite(client, hdr: dict, phone: str, role: str, name: str) -> str:
    r = await client.post(
        "/v1/users", headers=hdr, json={"name": name, "phone": phone, "role": role}
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


async def _job(client, hdr: dict, phone: str, name: str = "Customer") -> dict:
    r = await client.post(
        "/v1/service/jobs",
        headers=hdr,
        json={
            "customer": {"name": name, "phone": phone},
            "job_type": "paid_service",
            "tractor_model": "Mahindra 575 DI",
            "complaint": "Hydraulic lift is weak",
        },
    )
    assert r.status_code == 201, r.text
    return r.json()


async def _world(client) -> dict:
    await _seed_locations()
    a, owner_a, _, _ = await make_dealer_and_owner("Dealer A", "9100000001")
    b, owner_b, _, _ = await make_dealer_and_owner("Dealer B", "9200000001")
    h_a = _hdr(owner_a, "owner", a)
    h_b = _hdr(owner_b, "owner", b)
    sales_a = await _invite(client, h_a, "9100000002", "sales", "Sales A")
    service_a = await _invite(client, h_a, "9100000003", "service", "Service A")
    recovery_a = await _invite(client, h_a, "9100000004", "recovery", "Recovery A")
    job_a = await _job(client, h_a, FARMER_PHONE, "Sunita Pawar")
    job_b = await _job(client, h_b, FARMER_PHONE, "Sunita Pawar")
    job_other = await _job(client, h_a, OTHER_PHONE, "Other Farmer")
    return {
        "a": a,
        "b": b,
        "owner_a": owner_a,
        "owner_b": owner_b,
        "h_a": h_a,
        "h_b": h_b,
        "sales_a": sales_a,
        "service_a": service_a,
        "recovery_a": recovery_a,
        "hs_a": _hdr(sales_a, "sales", a),
        "hsv_a": _hdr(service_a, "service", a),
        "hr_a": _hdr(recovery_a, "recovery", a),
        "customer_a": job_a["customer_id"],
        "job_a": job_a,
        "customer_b": job_b["customer_id"],
        "job_b": job_b,
        "customer_other": job_other["customer_id"],
        "job_other": job_other,
    }


def test_triage_is_deterministic_and_multilingual():
    assert support_triage.triage("My tractor engine has a problem").category == "complaint"
    assert support_triage.triage("इंजन में समस्या है").category == "complaint"
    assert support_triage.triage("ट्रॅक्टरला अडचण आहे").category == "complaint"
    assert support_triage.triage("Book a service for my tractor").category == "service_request"
    assert support_triage.triage("सर्विस बुक करा").category == "service_request"
    assert support_triage.triage("Oil filter किती आहे?").category == "parts_inquiry"
    assert support_triage.triage("स्पेअर पार्ट हवा आहे").category == "parts_inquiry"
    assert support_triage.triage("Please call me back").category == "callback"
    assert support_triage.triage("Hello there").category == "general"
    # Explicit category wins over keywords.
    assert support_triage.triage("oil leak", category="complaint").category == "complaint"
    # Urgency detection across languages.
    assert support_triage.triage("Tractor breakdown near highway").priority == "urgent"
    assert support_triage.triage("आज ही सर्व्हिस हवी आहे").priority == "high"
    assert support_triage.triage("Routine service").priority == "normal"
    assert support_triage.triage("anything", explicit_priority="urgent").priority == "urgent"

    for language in ("en", "hi", "mr"):
        ack = support_triage.acknowledgement(7, language)
        assert "#7" in ack
        for forbidden in ("₹", "price", "किंमत", "कीमत", "discount", "delivery", "subsidy"):
            assert forbidden.casefold() not in ack.casefold()
    assert support_triage.acknowledgement(7, "xx") == support_triage.acknowledgement(7, "en")


@pytest.mark.asyncio
async def test_farmer_support_flow_and_dealer_inbox_handoff(client):
    w = await _world(client)
    farmer = await _farmer(client)

    # Only the signed-in farmer's own customer records at each dealer are listed.
    dealers = (await client.get("/v1/farmer/support/dealers", headers=farmer)).json()
    assert {d["dealer_name"] for d in dealers} == {"Dealer A", "Dealer B"}
    by_name = {d["dealer_name"]: d for d in dealers}
    assert by_name["Dealer A"]["customer_id"] == w["customer_a"]
    assert by_name["Dealer B"]["customer_id"] == w["customer_b"]

    body = {
        "customer_id": w["customer_a"],
        "subject": "Hydraulic lift issue",
        "description": "The hydraulic lift is not working and there is a leak.",
        "service_job_id": w["job_a"]["id"],
        "language": "mr",
        "client_key": "farmer-case-key-1",
    }
    r = await client.post("/v1/farmer/support/cases", headers=farmer, json=body)
    assert r.status_code == 201, r.text
    ack = r.json()
    assert ack["case_no"] == 1
    assert ack["category"] == "complaint"
    assert ack["priority"] == "normal"
    assert ack["status"] == "open" and ack["acknowledged"] is True
    assert "#1" in ack["message"] and "केस" in ack["message"]  # Marathi acknowledgement
    for forbidden in ("₹", "price", "किंमत", "discount", "delivery", "subsidy"):
        assert forbidden.casefold() not in ack["message"].casefold()

    # Retrying the same create does not duplicate the case.
    retry = await client.post("/v1/farmer/support/cases", headers=farmer, json=body)
    assert retry.status_code == 201
    assert retry.json()["case_id"] == ack["case_id"]
    assert retry.json()["case_no"] == 1
    cases = (await client.get("/v1/farmer/support/cases", headers=farmer)).json()
    assert len(cases) == 1

    detail = (await client.get(f"/v1/farmer/support/cases/{ack['case_id']}", headers=farmer)).json()
    assert detail["service_job_id"] == w["job_a"]["id"]
    assert [e["type"] for e in detail["events"]] == ["created", "acknowledged"]

    # Own service jobs: status only, no estimate/final money fields.
    jobs = (
        await client.get(
            "/v1/farmer/support/service-jobs",
            params={"customer_id": w["customer_a"]},
            headers=farmer,
        )
    ).json()
    assert [j["job_no"] for j in jobs] == [1]
    assert jobs[0]["status"] == "open"
    assert "estimate_amount" not in jobs[0] and "final_amount" not in jobs[0]

    # Parts: availability only, never prices.
    for part in (
        {
            "part_no": "OF-1",
            "description": "Oil Filter",
            "unit_price": "999.00",
            "qty_on_hand": "5",
            "min_qty": "2",
        },
        {"part_no": "BP-9", "description": "Brake Pad", "unit_price": "450.00", "qty_on_hand": "0"},
        {
            "part_no": "BL-7",
            "description": "Belt",
            "unit_price": "250.00",
            "qty_on_hand": "1",
            "min_qty": "1",
        },
    ):
        pr = await client.post("/v1/parts", headers=w["h_a"], json=part)
        assert pr.status_code == 201, pr.text
    parts = (
        await client.get(
            "/v1/farmer/support/parts",
            params={"customer_id": w["customer_a"], "q": "oil"},
            headers=farmer,
        )
    ).json()
    assert parts == [
        {
            "part_no": "OF-1",
            "description": "Oil Filter",
            "availability": "in_stock",
            "in_stock": True,
        }
    ]
    all_parts = (
        await client.get(
            "/v1/farmer/support/parts", params={"customer_id": w["customer_a"]}, headers=farmer
        )
    ).json()
    assert {p["part_no"]: p["availability"] for p in all_parts} == {
        "OF-1": "in_stock",
        "BP-9": "out_of_stock",
        "BL-7": "low_stock",
    }
    assert all("price" not in key for p in all_parts for key in p)
    # LIKE wildcards are escaped: "%" matches literal text, not everything.
    wildcard = (
        await client.get(
            "/v1/farmer/support/parts",
            params={"customer_id": w["customer_a"], "q": "%"},
            headers=farmer,
        )
    ).json()
    assert wildcard == []

    # Dealer A staff see the case in the inbox and take it over.
    inbox = (await client.get("/v1/support/cases", headers=w["hs_a"])).json()
    assert [c["id"] for c in inbox] == [ack["case_id"]]
    assert inbox[0]["needs_human"] is True and inbox[0]["assigned_user_id"] is None
    summary = (await client.get("/v1/support/summary", headers=w["hs_a"])).json()
    assert summary == {"open": 1, "unassigned": 1, "urgent": 0, "needs_human": 1}

    staff_detail = (
        await client.get(f"/v1/support/cases/{ack['case_id']}", headers=w["hs_a"])
    ).json()
    assert staff_detail["customer_name"] == "Sunita Pawar"
    assert staff_detail["service_job"]["job_no"] == 1

    taken = (
        await client.post(f"/v1/support/cases/{ack['case_id']}/take-over", headers=w["hs_a"])
    ).json()
    assert taken["assigned_user_id"] == w["sales_a"]
    assert taken["status"] == "in_progress" and taken["needs_human"] is False

    # Owner can reassign to another support staff member.
    assigned = (
        await client.post(
            f"/v1/support/cases/{ack['case_id']}/assign",
            headers=w["h_a"],
            json={"user_id": w["service_a"]},
        )
    ).json()
    assert assigned["assigned_user_id"] == w["service_a"]

    reply_body = {
        "body": "We have ordered the seal; we will update you here.",
        "client_key": "reply-key-1",
    }
    r1 = await client.post(
        f"/v1/support/cases/{ack['case_id']}/reply", headers=w["hs_a"], json=reply_body
    )
    assert r1.status_code == 201, r1.text
    r2 = await client.post(
        f"/v1/support/cases/{ack['case_id']}/reply", headers=w["hs_a"], json=reply_body
    )
    assert r2.status_code == 201 and r2.json()["id"] == r1.json()["id"]

    farmer_detail = (
        await client.get(f"/v1/farmer/support/cases/{ack['case_id']}", headers=farmer)
    ).json()
    replies = [e for e in farmer_detail["events"] if e["type"] == "staff_reply"]
    assert len(replies) == 1 and replies[0]["body"] == reply_body["body"]
    assert farmer_detail["first_response_at"] is not None

    # Status transitions: resolving works, then jumping back to in_progress is refused.
    resolved = await client.post(
        f"/v1/support/cases/{ack['case_id']}/status",
        headers=w["hs_a"],
        json={"status": "resolved"},
    )
    assert resolved.status_code == 200 and resolved.json()["status"] == "resolved"
    bad = await client.post(
        f"/v1/support/cases/{ack['case_id']}/status",
        headers=w["hs_a"],
        json={"status": "in_progress"},
    )
    assert bad.status_code == 409 and bad.json()["detail"] == "invalid_transition"

    # A new customer message reopens the resolved case and flags it for staff.
    msg = await client.post(
        f"/v1/farmer/support/cases/{ack['case_id']}/messages",
        headers=farmer,
        json={"body": "It is still leaking."},
    )
    assert msg.status_code == 201, msg.text
    reopened = (
        await client.get(f"/v1/farmer/support/cases/{ack['case_id']}", headers=farmer)
    ).json()
    assert reopened["status"] == "open" and reopened["resolved_at"] is None
    assert reopened["needs_human"] is True

    # Summary reflects the reopened case again.
    summary = (await client.get("/v1/support/summary", headers=w["hs_a"])).json()
    assert summary["open"] == 1


@pytest.mark.asyncio
async def test_support_isolation_between_farmers_and_dealers(client):
    w = await _world(client)
    farmer = await _farmer(client, FARMER_PHONE)
    other = await _farmer(client, OTHER_PHONE)

    # Farmer 1 creates a case at dealer A.
    r = await client.post(
        "/v1/farmer/support/cases",
        headers=farmer,
        json={
            "customer_id": w["customer_a"],
            "subject": "Service request",
            "description": "Please book a service for my tractor.",
            "language": "en",
        },
    )
    assert r.status_code == 201, r.text
    case_a = r.json()["case_id"]

    # Farmer 1 can also open a case at dealer B, with its own case numbering.
    r_b = await client.post(
        "/v1/farmer/support/cases",
        headers=farmer,
        json={
            "customer_id": w["customer_b"],
            "subject": "Parts enquiry",
            "description": "Do you have an oil filter in stock?",
            "language": "hi",
        },
    )
    assert r_b.status_code == 201 and r_b.json()["case_no"] == 1
    case_b = r_b.json()["case_id"]

    # Another farmer cannot read or act on farmer 1's records, at any dealer.
    assert (
        await client.post(
            "/v1/farmer/support/cases",
            headers=other,
            json={
                "customer_id": w["customer_a"],
                "subject": "Probe",
                "description": "Trying to open a case on someone else's record",
            },
        )
    ).status_code == 404
    assert (
        await client.get(f"/v1/farmer/support/cases/{case_a}", headers=other)
    ).status_code == 404
    assert (
        await client.post(
            f"/v1/farmer/support/cases/{case_a}/messages",
            headers=other,
            json={"body": "hello"},
        )
    ).status_code == 404
    assert (
        await client.get(
            "/v1/farmer/support/service-jobs",
            params={"customer_id": w["customer_a"]},
            headers=other,
        )
    ).status_code == 404
    assert (
        await client.get(
            "/v1/farmer/support/parts",
            params={"customer_id": w["customer_a"]},
            headers=other,
        )
    ).status_code == 404
    assert (await client.get("/v1/farmer/support/cases", headers=other)).json() == []
    # Other farmer's own customer id is not accessible to farmer 1 either.
    assert (
        await client.post(
            "/v1/farmer/support/cases",
            headers=farmer,
            json={
                "customer_id": w["customer_other"],
                "subject": "Probe",
                "description": "Not my customer record",
            },
        )
    ).status_code == 404
    # Linking another customer's service job is rejected.
    assert (
        await client.post(
            "/v1/farmer/support/cases",
            headers=farmer,
            json={
                "customer_id": w["customer_a"],
                "subject": "Wrong job",
                "description": "Linked to someone else's job",
                "service_job_id": w["job_other"]["id"],
            },
        )
    ).status_code == 422

    # Dealer A staff cannot see or touch dealer B's case, and vice versa.
    a_cases = (await client.get("/v1/support/cases", headers=w["h_a"])).json()
    assert [c["id"] for c in a_cases] == [case_a]
    b_cases = (await client.get("/v1/support/cases", headers=w["h_b"])).json()
    assert [c["id"] for c in b_cases] == [case_b]
    for path, method, kwargs in (
        (f"/v1/support/cases/{case_b}", "get", {}),
        (f"/v1/support/cases/{case_b}/take-over", "post", {}),
        (
            f"/v1/support/cases/{case_b}/reply",
            "post",
            {"json": {"body": "cross tenant", "client_key": "cross-tenant-1"}},
        ),
        (f"/v1/support/cases/{case_b}/status", "post", {"json": {"status": "resolved"}}),
    ):
        resp = await getattr(client, method)(path, headers=w["h_a"], **kwargs)
        assert resp.status_code == 404, (path, resp.text)

    # A staff member from dealer B cannot be assigned to a dealer A case.
    r = await client.post(
        f"/v1/support/cases/{case_a}/assign",
        headers=w["h_a"],
        json={"user_id": w["owner_b"]},
    )
    assert r.status_code == 404
    # Non-support roles cannot use the support inbox or assign.
    assert (await client.get("/v1/support/cases", headers=w["hr_a"])).status_code == 403
    assert (
        await client.post(
            f"/v1/support/cases/{case_a}/assign",
            headers=w["hs_a"],
            json={"user_id": w["service_a"]},
        )
    ).status_code == 403

    # Role boundary between farmer and staff endpoints.
    assert (await client.get("/v1/farmer/support/cases", headers=w["h_a"])).status_code == 403
    assert (await client.get("/v1/support/cases", headers=farmer)).status_code == 403
    assert (await client.get("/v1/support/cases")).status_code == 401
    assert (await client.get("/v1/farmer/support/cases")).status_code == 401
