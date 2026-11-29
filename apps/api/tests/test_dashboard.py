"""Owner dashboard + daily WhatsApp brief."""

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from packages.channels.whatsapp.factory import reset_provider
from packages.channels.whatsapp.fake import FakeWhatsAppProvider
from sqlalchemy import select

from app.core.db import SessionLocal
from app.models import Dealer, JobRun, Lead, OutboxItem
from app.security.tenant import set_tenant_context
from app.services import brief_service, outbox_service
from tests._helpers import future, make_dealer_and_owner, token_for
from tests.test_routing import _interest, _leads, _world

IST = ZoneInfo("Asia/Kolkata")


def _hdr(user_id: str, role: str, dealer_id: str) -> dict:
    return {"Authorization": f"Bearer {token_for(user_id, role, dealer_id)}"}


async def _lead(client, hdr, phone: str, **extra) -> dict:
    body = {
        "name": f"Farmer {phone[-2:]}",
        "phone": phone,
        "source": "facebook",
        "next_action_at": future(),
        **extra,
    }
    r = await client.post("/v1/leads", headers=hdr, json=body)
    assert r.status_code == 201, r.text
    return r.json()


async def _transition(client, hdr, lead_id: str, to: str, **extra) -> None:
    r = await client.post(
        f"/v1/leads/{lead_id}/transition", headers=hdr, json={"to_stage": to, **extra}
    )
    assert r.status_code == 200, r.text


async def _make_overdue(lead_id: str, hours: int = 5) -> None:
    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
        lead = await s.get(Lead, lead_id)
        lead.next_action_at = datetime.now(UTC) - timedelta(hours=hours)


async def _invite(client, hdr, phone: str, role: str = "sales", name: str = "Sachin") -> str:
    r = await client.post(
        "/v1/users", headers=hdr, json={"name": name, "phone": phone, "role": role}
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


# ------------------------------------------------------------------ dashboard


@pytest.mark.asyncio
async def test_dashboard_counts(client):
    dealer, owner, _, _ = await make_dealer_and_owner("Nashik Tractors", "9101000001")
    hdr = _hdr(owner, "owner", dealer)
    sales = await _invite(client, hdr, "9101000002")

    a = await _lead(client, hdr, "9876100001", score="hot", model_interest="Mahindra 575")
    b = await _lead(client, hdr, "9876100002", owner_user_id=sales)
    c = await _lead(client, hdr, "9876100003", source="walk_in")
    d = await _lead(client, hdr, "9876100004")
    await _make_overdue(a["id"], hours=6)
    await _make_overdue(b["id"], hours=2)
    await _transition(client, hdr, c["id"], "contacted", next_action_at=future())
    await _transition(client, hdr, d["id"], "lost", lost_reason="price")

    r = await client.get("/v1/dealer/dashboard", headers=hdr)
    assert r.status_code == 200, r.text
    dash = r.json()
    assert dash["dealer_name"] == "Nashik Tractors"
    t = dash["totals"]
    assert t["open_leads"] == 3
    assert t["hot_open"] == 1
    assert t["new_today"] == 4
    assert t["overdue"] == 2
    assert t["lost_mtd"] == 1
    assert t["won_mtd"] == 0

    stages = {p["stage"]: p["count"] for p in dash["pipeline"]}
    assert stages == {
        "new": 2,
        "contacted": 1,
        "qualified": 0,
        "visit_planned": 0,
        "negotiation": 0,
    }
    assert {s["source"]: s["count"] for s in dash["sources_mtd"]} == {"facebook": 3, "walk_in": 1}

    # oldest overdue first
    assert [x["lead_id"] for x in dash["overdue_leads"]] == [a["id"], b["id"]]
    assert dash["overdue_leads"][0]["model_interest"] == "Mahindra 575"

    staff = {s["user_id"]: s for s in dash["staff"]}
    assert dash["staff"][0]["role"] == "owner"  # owner listed first
    assert staff[sales]["open_leads"] == 1
    assert staff[sales]["overdue"] == 1
    assert staff[owner]["open_leads"] == 2


@pytest.mark.asyncio
async def test_dashboard_owner_only_and_tenant_scoped(client):
    da, oa, _, _ = await make_dealer_and_owner("A", "9102000001")
    db, ob, _, _ = await make_dealer_and_owner("B", "9102000002")
    ha, hb = _hdr(oa, "owner", da), _hdr(ob, "owner", db)
    await _lead(client, ha, "9876200001")
    await _lead(client, ha, "9876200002")

    sales = await _invite(client, ha, "9102000003")
    r = await client.get("/v1/dealer/dashboard", headers=_hdr(sales, "sales", da))
    assert r.status_code == 403

    r = await client.get("/v1/dealer/dashboard", headers=hb)
    assert r.status_code == 200
    assert r.json()["totals"]["open_leads"] == 0
    assert r.json()["overdue_leads"] == []


@pytest.mark.asyncio
async def test_dashboard_guide_sla(client):
    near, *_rest, farmer = await _world(client)
    r = await _interest(client, farmer)
    assert r.status_code == 201, r.text

    dash = (await client.get("/v1/dealer/dashboard", headers=near["h"])).json()
    assert dash["guide"]["pending"] == 1
    assert dash["guide"]["received_30d"] == 1
    assert dash["guide"]["response_rate_30d"] is None  # nothing resolved yet
    assert len(dash["guide_leads"]) == 1

    # any staff action = responded
    lead = (await _leads(client, near))[0]
    await _transition(client, near["h"], lead["id"], "contacted", next_action_at=future())
    dash = (await client.get("/v1/dealer/dashboard", headers=near["h"])).json()
    assert dash["guide"]["pending"] == 0
    assert dash["guide"]["responded_30d"] == 1
    assert dash["guide"]["response_rate_30d"] == 1.0


# ------------------------------------------------------------------ brief settings


@pytest.mark.asyncio
async def test_brief_settings(client):
    dealer, owner, _, _ = await make_dealer_and_owner("A", "9103000001")
    hdr = _hdr(owner, "owner", dealer)
    r = await client.get("/v1/dealer/brief-settings", headers=hdr)
    assert r.json() == {"enabled": True, "time": "08:30", "language": "mr"}

    for bad in ("04:00", "08:40", "8:30", "12:00"):
        r = await client.put(
            "/v1/dealer/brief-settings", headers=hdr, json={"enabled": True, "time": bad}
        )
        assert r.status_code == 422, bad

    r = await client.put(
        "/v1/dealer/brief-settings", headers=hdr, json={"enabled": False, "time": "07:15"}
    )
    assert r.status_code == 200
    assert r.json()["enabled"] is False and r.json()["time"] == "07:15"

    sales = await _invite(client, hdr, "9103000002")
    r = await client.put(
        "/v1/dealer/brief-settings",
        headers=_hdr(sales, "sales", dealer),
        json={"enabled": True, "time": "07:15"},
    )
    assert r.status_code == 403


@pytest.mark.asyncio
async def test_brief_preview_text(client):
    dealer, owner, _, _ = await make_dealer_and_owner("A", "9104000001", owner_name="Prakash")
    hdr = _hdr(owner, "owner", dealer)
    a = await _lead(client, hdr, "9876400001", model_interest="Swaraj 744", score="hot")
    await _make_overdue(a["id"])

    p = (await client.get("/v1/dealer/brief/preview", headers=hdr)).json()
    assert p["template_name"] == "owner_daily_brief_v1"
    assert p["language"] == "mr"
    v = p["template_vars"]
    assert v["1"] == "Prakash" and v["4"] == "1" and v["5"] == "1" and v["6"] == "1"
    assert v["9"].endswith("(Swaraj 744)")
    assert "{{" not in p["text"] and "Swaraj 744" in p["text"]


# ------------------------------------------------------------------ brief job


def _ist(h: int, m: int = 0) -> datetime:
    today = datetime.now(IST).date()
    return datetime(today.year, today.month, today.day, h, m, tzinfo=IST).astimezone(UTC)


@pytest.mark.asyncio
async def test_brief_job_sends_once_per_owner_per_day(client):
    reset_provider()
    FakeWhatsAppProvider.sent.clear()
    dealer, owner, owner_phone, _ = await make_dealer_and_owner("A", "9105000001")
    hdr = _hdr(owner, "owner", dealer)
    await _invite(client, hdr, "9105000002", role="sales")  # sales gets no brief
    await _lead(client, hdr, "9876500001")

    assert (await brief_service.send_daily_briefs(now=_ist(8, 0)))["dealers_due"] == 0
    out = await brief_service.send_daily_briefs(now=_ist(8, 30))
    assert out == {"status": "done", "dealers_due": 1, "queued": 1, "skipped": 0}
    again = await brief_service.send_daily_briefs(now=_ist(8, 45))
    assert again["queued"] == 0 and again["skipped"] == 1

    res = await outbox_service.process_pending()
    assert res["sent"] == 1
    sent = FakeWhatsAppProvider.sent[-1]
    assert sent["kind"] == "template" and sent["template"] == "owner_daily_brief_v1"
    assert sent["to"] == owner_phone
    assert sent["vars"]["language"] == "mr"

    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
        row = await s.scalar(select(OutboxItem).where(OutboxItem.dealer_id == dealer))
        assert row.recipient_user_id is not None and row.customer_id is None
        assert row.message_id is None  # staff messages never enter customer conversations
        run = await s.scalar(select(JobRun).where(JobRun.job_name == "send_daily_brief"))
        assert run.status == "done" and run.payload == {"owners": [owner]}


@pytest.mark.asyncio
async def test_brief_job_respects_settings_and_window(client):
    d1, o1, _, _ = await make_dealer_and_owner("Off", "9106000001")
    d2, o2, _, _ = await make_dealer_and_owner("Early", "9106000002")
    await client.put(
        "/v1/dealer/brief-settings",
        headers=_hdr(o1, "owner", d1),
        json={"enabled": False, "time": "08:30"},
    )
    await client.put(
        "/v1/dealer/brief-settings",
        headers=_hdr(o2, "owner", d2),
        json={"enabled": True, "time": "06:00"},
    )

    # 08:30 is inside the 06:00 dealer's window, the disabled one never sends
    out = await brief_service.send_daily_briefs(now=_ist(8, 30))
    assert out["dealers_due"] == 1 and out["queued"] == 1
    # more than 3 h late: stale, skipped
    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
        (await s.get(Dealer, d1)).brief_enabled = True
    assert (await brief_service.send_daily_briefs(now=_ist(11, 45)))["dealers_due"] == 0


@pytest.mark.asyncio
async def test_brief_to_deactivated_owner_is_rejected(client):
    reset_provider()
    FakeWhatsAppProvider.sent.clear()
    dealer, owner, _, _ = await make_dealer_and_owner("A", "9107000001")
    await brief_service.send_daily_briefs(now=_ist(8, 30))
    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
        from app.models import User

        (await s.get(User, owner)).active = False
    res = await outbox_service.process_pending()
    assert res["rejected"] == 1 and FakeWhatsAppProvider.sent == []
