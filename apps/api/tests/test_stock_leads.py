"""Used stock <-> leads: matching rules, share on WhatsApp, interest, public listing link."""

import time
from decimal import Decimal
from types import SimpleNamespace
from urllib.parse import urlparse

import pytest
from sqlalchemy import text

from app.core.db import SessionLocal
from app.models import LeadEvent, LeadStockLink, OutboxItem
from app.services import stock_match_service as sm
from tests._helpers import future
from tests.test_agent import _admin, _fetch
from tests.test_stock import _stock, _world


def _L(**kw):
    base = {"hp_wanted": None, "budget_max": None, "model_interest": None}
    return SimpleNamespace(**{**base, **kw})


def _S(**kw):
    base = {"hp": 47, "asking_price": Decimal("425000"), "brand": "Mahindra", "model": "575 DI"}
    return SimpleNamespace(**{**base, **kw})


def test_match_rules():
    assert sm.hp_of(_L(model_interest="Need 45 HP for rotavator")) == 45
    assert sm.hp_of(_L(hp_wanted=50, model_interest="35 hp")) == 50
    assert sm.match(_L(), _S()) is None  # nothing to go on
    m = sm.match(_L(hp_wanted=45), _S())
    assert m.score == 3 and m.reasons == ["hp"]
    assert sm.match(_L(hp_wanted=55), _S()).reasons == ["hp_near"]
    assert sm.match(_L(hp_wanted=60), _S()) is None  # 13 HP apart
    assert sm.match(_L(budget_max=Decimal("400000")), _S()).reasons == ["budget_near"]
    assert sm.match(_L(budget_max=Decimal("380000")), _S()) is None  # > budget + 10 %
    m = sm.match(_L(model_interest="mahindra 575 chahiye"), _S())
    assert set(m.reasons) == {"brand", "model"} and m.score == 4
    assert sm.match(_L(model_interest="Swaraj 744"), _S()) is None
    assert sm.fmt_inr(Decimal("425000")) == "₹4,25,000"


async def _lead(client, h, name, phone, **kw) -> dict:
    body = {"name": name, "phone": phone, "source": "walk_in", "next_action_at": future()}
    body.update({k: v for k, v in kw.items() if k in ("model_interest", "language")})
    r = await client.post("/v1/leads", headers=h, json=body)
    assert r.status_code == 201, r.text
    lead = r.json()
    extra = {k: v for k, v in kw.items() if k in ("hp_wanted", "budget_max")}
    if extra:
        r = await client.patch(f"/v1/leads/{lead['id']}", headers=h, json=extra)
        assert r.status_code == 200, r.text
        lead = r.json()
    return lead


async def _window(customer_id: str, *, open_: bool = True, consent: bool = False):
    async with SessionLocal() as s, s.begin():
        await _admin(s)
        if open_:
            await s.execute(
                text(
                    "INSERT INTO conversations"
                    " (dealer_id, customer_id, channel,"
                    " last_customer_message_at)"
                    " SELECT dealer_id, id, 'whatsapp',"
                    " now() FROM customers WHERE id = :c"
                ),
                {"c": customer_id},
            )
        if consent:
            await s.execute(
                text("UPDATE customers SET consent_whatsapp = true WHERE id = :c"),
                {"c": customer_id},
            )


@pytest.mark.asyncio
async def test_matches_both_ways_and_counts(client):
    w = await _world(client)
    item = await _stock(client, w["h"])  # Mahindra 575 DI, 47 HP, 4.25 L
    fit = await _lead(client, w["hs"], "Ramesh", "9812000001", hp_wanted=45, budget_max="450000")
    words = await _lead(
        client, w["hs"], "Sunil", "9812000002", model_interest="Mahindra 575 chahiye"
    )
    await _lead(client, w["hs"], "Vijay", "9812000003", hp_wanted=60)  # too big
    await _lead(client, w["hs"], "Anil", "9812000004", budget_max="300000")  # too costly
    assert fit["hp_wanted"] == 45 and fit["budget_max"] == "450000.00"

    r = await client.get(f"/v1/stock/{item['id']}/matches", headers=w["hs"])
    assert r.status_code == 200, r.text
    rows = r.json()
    assert [x["customer_name"] for x in rows] == ["Ramesh", "Sunil"]
    assert rows[0]["reasons"] == ["hp", "budget"] and rows[0]["link"] is None
    assert (await client.get("/v1/stock", headers=w["h"])).json()[0]["match_count"] == 2

    r = await client.get(f"/v1/stock/for-lead/{words['id']}", headers=w["hs"])
    [x] = r.json()
    assert x["stock_id"] == item["id"] and set(x["reasons"]) == {"brand", "model"}
    assert x["asking_price"] == "425000.00"

    # Not interested: still listed (last), no longer counted.
    r = await client.post(
        f"/v1/stock/{item['id']}/interest",
        headers=w["hs"],
        json={"lead_id": words["id"], "status": "not_interested"},
    )
    assert r.status_code == 204
    assert (await client.get("/v1/stock", headers=w["h"])).json()[0]["match_count"] == 1
    rows = (await client.get(f"/v1/stock/{item['id']}/matches", headers=w["hs"])).json()
    assert rows[-1]["link"]["status"] == "not_interested"

    # Interested floats to the top and fills an empty model_interest.
    await client.post(
        f"/v1/stock/{item['id']}/interest",
        headers=w["hs"],
        json={"lead_id": fit["id"], "status": "interested"},
    )
    rows = (await client.get(f"/v1/stock/{item['id']}/matches", headers=w["hs"])).json()
    assert rows[0]["customer_name"] == "Ramesh" and rows[0]["link"]["status"] == "interested"
    lead = (await client.get(f"/v1/leads/{fit['id']}", headers=w["hs"])).json()
    assert lead["model_interest"] == "Mahindra 575 DI"


@pytest.mark.asyncio
async def test_share_in_window_is_session_message_and_idempotent(client):
    w = await _world(client)
    item = await _stock(client, w["h"])
    lead = await _lead(client, w["hs"], "Ramesh", "9812000011", hp_wanted=47, language="en")
    await _window(lead["customer_id"])

    body = {"lead_id": lead["id"], "client_key": "share-0001"}
    r = await client.post(f"/v1/stock/{item['id']}/share", headers=w["hs"], json=body)
    assert r.status_code == 201, r.text
    assert r.json()["channel"] == "wa_session"
    assert r.json()["link"]["status"] == "shared" and r.json()["link"]["share_count"] == 1
    again = await client.post(f"/v1/stock/{item['id']}/share", headers=w["hs"], json=body)
    assert again.json()["outbox_id"] == r.json()["outbox_id"]

    [row] = await _fetch(OutboxItem)
    msg = row.payload["body"]
    assert "Mahindra 575 DI · 2017 · 47 HP" in msg and "₹4,25,000" in msg
    assert "/s/" in msg and "?l=en" in msg and "MH15" not in msg.upper()
    kinds = [e.payload.get("kind") for e in await _fetch(LeadEvent, type="note")]
    assert "stock_shared" in kinds


@pytest.mark.asyncio
async def test_share_outside_window_needs_consent_and_template(client):
    w = await _world(client)
    item = await _stock(client, w["h"])
    lead = await _lead(client, w["hs"], "Sunil", "9812000021", hp_wanted=47)
    url = f"/v1/stock/{item['id']}/share"

    r = await client.post(
        url, headers=w["hs"], json={"lead_id": lead["id"], "client_key": "share-0002"}
    )
    assert r.status_code == 409 and r.json()["detail"] == "no_whatsapp_consent"

    await _window(lead["customer_id"], open_=False, consent=True)
    r = await client.post(
        url, headers=w["hs"], json={"lead_id": lead["id"], "client_key": "share-0003"}
    )
    assert r.status_code == 201 and r.json()["channel"] == "wa_template"
    [row] = await _fetch(OutboxItem)
    assert row.payload["template_name"] == "used_stock_share_v1"
    assert row.payload["template_vars"]["price"] == "₹4,25,000"
    assert row.payload["template_vars"]["url"].endswith("?l=mr")  # customer language

    async with SessionLocal() as s, s.begin():
        await _admin(s)
        await s.execute(text("UPDATE customers SET opted_out_at = now()"))
    r = await client.post(
        url, headers=w["hs"], json={"lead_id": lead["id"], "client_key": "share-0004"}
    )
    assert r.status_code == 409 and r.json()["detail"] == "opted_out"


@pytest.mark.asyncio
async def test_cannot_share_sold_stock_or_across_tenants(client):
    a = await _world(client, 1)
    b = await _world(client, 2)
    item = await _stock(client, a["h"])
    lead_a = await _lead(client, a["hs"], "Ramesh", "9812000031", hp_wanted=47)
    lead_b = await _lead(client, b["hs"], "Other", "9812000032", hp_wanted=47)

    r = await client.post(
        f"/v1/stock/{item['id']}/share",
        headers=a["hs"],
        json={"lead_id": lead_b["id"], "client_key": "share-0005"},
    )
    assert r.status_code == 404 and r.json()["detail"] == "lead_not_found"
    assert (await client.get(f"/v1/stock/{item['id']}/matches", headers=b["h"])).status_code == 404
    assert (
        await client.get(f"/v1/stock/for-lead/{lead_a['id']}", headers=b["h"])
    ).status_code == 404
    assert (await client.get(f"/v1/stock/{item['id']}/matches", headers=a["hm"])).status_code == 403

    r = await client.post(
        f"/v1/stock/{item['id']}/sell",
        headers=a["h"],
        json={
            "customer": {"name": "Buyer", "phone": "9812000039"},
            "sold_price": "420000",
            "amount_received": "420000",
        },
    )
    assert r.status_code == 200, r.text
    r = await client.post(
        f"/v1/stock/{item['id']}/share",
        headers=a["hs"],
        json={"lead_id": lead_a["id"], "client_key": "share-0006"},
    )
    assert r.status_code == 409 and r.json()["detail"] == "stock_not_available"
    assert (await client.get(f"/v1/stock/{item['id']}/matches", headers=a["hs"])).json() == []


@pytest.mark.asyncio
async def test_public_listing_link(client):
    w = await _world(client)
    item = await _stock(client, w["h"], description="Single owner, new tyres")
    lead = await _lead(client, w["hs"], "Ramesh", "9812000041", hp_wanted=47)
    await _window(lead["customer_id"])
    await client.post(
        f"/v1/stock/{item['id']}/share",
        headers=w["hs"],
        json={"lead_id": lead["id"], "client_key": "share-0007"},
    )
    [row] = await _fetch(OutboxItem)
    token = urlparse(row.payload["body"].split()[-1]).path.rsplit("/", 1)[-1]

    r = await client.get(f"/v1/public/listings/{token}")  # no auth header
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["brand"] == "Mahindra" and d["asking_price"] == "425000.00"
    assert d["status"] == "available" and d["description"] == "Single owner, new tyres"
    assert "registration_no" not in d and "purchase_price" not in d
    assert r.headers["cache-control"] == "no-store"
    await client.get(f"/v1/public/listings/{token}")

    [link] = await _fetch(LeadStockLink)
    assert link.view_count == 2 and link.first_viewed_at is not None
    viewed = [
        e for e in await _fetch(LeadEvent, type="note") if e.payload.get("kind") == "stock_viewed"
    ]
    assert len(viewed) == 1  # first open only
    rows = (await client.get(f"/v1/stock/{item['id']}/matches", headers=w["hs"])).json()
    assert rows[0]["link"]["view_count"] == 2

    bad = token[:-1] + ("0" if token[-1] != "0" else "1")
    assert (await client.get(f"/v1/public/listings/{bad}")).status_code == 404
    expired = sm.share_token(link.id, int(time.time()) - 5)
    assert (await client.get(f"/v1/public/listings/{expired}")).status_code == 404

    # Sold: page still opens but hides price and gallery.
    await client.post(
        f"/v1/stock/{item['id']}/sell",
        headers=w["h"],
        json={
            "customer": {"name": "Buyer", "phone": "9812000049"},
            "sold_price": "420000",
            "amount_received": "420000",
        },
    )
    d = (await client.get(f"/v1/public/listings/{token}")).json()
    assert d["status"] == "gone" and d["asking_price"] is None


@pytest.mark.asyncio
async def test_auto_match_creates_stock_match_tasks(client):
    """When stock is added matching an open lead, a stock_match task is created."""
    w = await _world(client, n=8)

    # Create a lead with HP interest
    lead = (
        await client.post(
            "/v1/leads",
            headers=w["hs"],
            json={
                "name": "AutoMatch Farmer",
                "phone": "9800000081",
                "source": "walk_in",
                "model_interest": "Mahindra 575",
                "hp_wanted": 45,
                "budget_max": "500000",
                "next_action_at": future(1),
            },
        )
    ).json()

    # Add matching stock → should auto-create a stock_match task
    await _stock(client, w["h"], hp=47, brand="Mahindra", model="575 DI", asking_price="425000")

    from app.models import Task

    tasks = await _fetch(Task, lead_id=lead["id"], type="stock_match")
    assert len(tasks) == 1
    assert tasks[0].status == "pending"
    assert str(tasks[0].user_id) == w["sales"]


@pytest.mark.asyncio
async def test_auto_match_on_lead_create(client):
    """When a lead is created matching existing stock, a stock_match task is created."""
    w = await _world(client, n=9)

    # Add stock first
    await _stock(client, w["h"], hp=50, brand="Swaraj", model="744 FE", asking_price="380000")

    # Create a lead matching that stock
    lead = (
        await client.post(
            "/v1/leads",
            headers=w["hs"],
            json={
                "name": "Lead Match",
                "phone": "9800000091",
                "source": "walk_in",
                "model_interest": "Swaraj 744",
                "hp_wanted": 48,
                "budget_max": "400000",
                "next_action_at": future(1),
            },
        )
    ).json()

    from app.models import Task

    tasks = await _fetch(Task, lead_id=lead["id"], type="stock_match")
    assert len(tasks) == 1
