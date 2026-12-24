import pytest
from sqlalchemy import select

from app.core.db import SessionLocal
from app.models import FarmerAppeal
from app.security.tenant import set_tenant_context
from tests._helpers import make_platform_admin, token_for
from tests.test_farmer import _seed_locations
from tests.test_farmer_chat import farmer_headers


@pytest.mark.asyncio
async def test_only_the_farmer_and_platform_admin_can_see_and_review_an_appeal(client):
    await _seed_locations()
    farmer = await farmer_headers(client, "9876000301", 904101)
    other = await farmer_headers(client, "9876000302", 904101)
    admin_id, _ = await make_platform_admin("9007000303")
    admin = {"Authorization": f"Bearer {token_for(admin_id, 'platform_admin', None)}"}
    farmer_id = (await client.get("/v1/farmer/me", headers=farmer)).json()["id"]
    other_id = (await client.get("/v1/farmer/me", headers=other)).json()["id"]
    appeals = "/v1/farmer/appeal"
    queue = "/v1/admin/farmers/appeals"
    body = {"reason": "I was discussing irrigation and would like a review."}

    assert (await client.post(appeals, headers=farmer, json=body)).status_code == 409
    assert (
        await client.post(
            f"/v1/admin/farmers/{farmer_id}/suspend",
            headers=admin,
            json={"reason": "Moderation test"},
        )
    ).status_code == 200
    for _ in range(2):
        assert (await client.post(appeals, headers=farmer, json=body)).json() == {
            "status": "suspended",
            "appeal_received": True,
        }
    assert (await client.get(appeals, headers=other)).json() is None
    assert (await client.get(queue, headers=other)).status_code == 403
    item = (await client.get(appeals, headers=farmer)).json()
    assert item["reason"] == body["reason"] and item["decision"] is None
    assert [row["id"] for row in (await client.get(queue, headers=admin)).json()] == [item["id"]]

    async with SessionLocal() as session, session.begin():
        await set_tenant_context(
            session, dealer_id=None, is_platform_admin=False, farmer_id=other_id
        )
        assert (await session.scalars(select(FarmerAppeal))).all() == []

    decision = {"decision": "reinstate", "note": "The warning was applied in error."}
    url = f"{queue}/{item['id']}/decide"
    assert (await client.post(url, headers=farmer, json=decision)).status_code == 403
    reviewed = await client.post(url, headers=admin, json=decision)
    assert reviewed.status_code == 200, reviewed.text
    assert (await client.post(url, headers=admin, json=decision)).status_code == 409
    assert (await client.get(queue, headers=admin)).json() == []
    assert (await client.get(appeals, headers=farmer)).json()["review_note"] == decision["note"]
    assert (await client.get("/v1/farmer/me", headers=farmer)).json()["status"] == "active"
