from datetime import UTC, datetime

import pytest
from sqlalchemy import select

from app.core.db import SessionLocal
from app.models import BuyingInterest, Dealer, DealerServiceArea, FarmerConsent, Lead, LeadRoute
from app.security.tenant import set_tenant_context
from tests._helpers import make_dealer_and_owner
from tests.test_farmer import _seed_locations
from tests.test_farmer_chat import chat, farmer_headers

QUESTION = "I want to buy a Mahindra 575 DI next month"


async def make_candidate(name, phone, brand):
    dealer, *_ = await make_dealer_and_owner(name, phone)
    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
        row = await s.get(Dealer, dealer)
        assert row is not None
        row.brands = [brand]
        row.verified_at = datetime.now(UTC)
        s.add(DealerServiceArea(dealer_id=row.id, tehsil_id=904101, is_home=True))
    return dealer


@pytest.mark.asyncio
async def test_chat_interest_stays_private_until_owned_and_explicit_consent(client):
    await _seed_locations()
    farmer = await farmer_headers(client, "9876000201", 904101)
    other_farmer = await farmer_headers(client, "9876000202", 904101)
    selected = await make_candidate("Matching dealership", "9007000201", "Mahindra")
    unrelated = await make_candidate("Other dealership", "9007000202", "Sonalika")

    assert (await chat(client, farmer, "I do not want to buy a Mahindra 575 DI now"))[
        "buying_interest"
    ] is None
    assert (await chat(client, farmer, "I want to buy a Mahindra 575 DI"))[
        "buying_interest"
    ] is None
    draft = (await chat(client, farmer, QUESTION))["buying_interest"]
    assert draft["model"] == "Mahindra 575 DI" and draft["timeline"] == "1_3_months"
    assert (await chat(client, farmer, QUESTION))["buying_interest"]["id"] == draft["id"]
    assert (await client.get("/v1/farmer/interests", headers=farmer)).json() == []
    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
        [row] = (await s.scalars(select(BuyingInterest))).all()
        assert row.status == "draft" and row.consent_id is None and row.candidate_dealer_ids == []
        assert not (await s.scalars(select(FarmerConsent))).all()
        assert not (await s.scalars(select(Lead))).all()

    url = f"/v1/farmer/interests/{draft['id']}/consent"
    consent = {
        "consent_granted": True,
        "consent_version": draft["consent_version"],
        "consent_language": draft["consent_language"],
    }
    assert (await client.post(url, headers=other_farmer, json=consent)).status_code == 404
    denied = await client.post(url, headers=farmer, json={**consent, "consent_granted": False})
    assert denied.status_code == 422
    stale = await client.post(url, headers=farmer, json={**consent, "consent_version": "old"})
    assert stale.status_code == 409
    for _attempt in range(2):
        accepted = await client.post(url, headers=farmer, json=consent)
        assert accepted.status_code == 200, accepted.text
        assert accepted.json()["status"] == "assigned"
        assert accepted.json()["dealer_name"] == "Matching dealership"

    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=selected, is_platform_admin=False)
        [lead] = (await s.scalars(select(Lead))).all()
        assert lead.source == "kisan_mitra"
        assert "Mahindra" in lead.model_interest and "575 DI" in lead.model_interest
        assert len((await s.scalars(select(LeadRoute))).all()) == 1
        assert not (await s.scalars(select(FarmerConsent))).all()
        await set_tenant_context(s, dealer_id=unrelated, is_platform_admin=False)
        assert not (await s.scalars(select(Lead))).all()
        assert not (await s.scalars(select(LeadRoute))).all()
        await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
        [stored] = (await s.scalars(select(FarmerConsent))).all()
        assert stored.granted and stored.text_shown == draft["consent_text"]


@pytest.mark.asyncio
async def test_consented_chat_interest_waitlists_when_no_dealer_matches(client):
    await _seed_locations()
    farmer = await farmer_headers(client, "9876000203", 904101)
    draft = (
        await chat(
            client,
            farmer,
            "Next month",
            history=[{"role": "user", "text": "I want to buy a Mahindra 575 DI"}],
        )
    )["buying_interest"]
    response = await client.post(
        f"/v1/farmer/interests/{draft['id']}/consent",
        headers=farmer,
        json={
            "consent_granted": True,
            "consent_version": draft["consent_version"],
            "consent_language": draft["consent_language"],
        },
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "waitlist"
    assert response.json()["dealer_name"] is None
    interests = (await client.get("/v1/farmer/interests", headers=farmer)).json()
    assert [interest["id"] for interest in interests] == [draft["id"]]
