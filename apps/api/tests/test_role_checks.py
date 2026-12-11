import pytest

from tests._helpers import make_dealer_and_owner, token_for


@pytest.mark.asyncio
async def test_sales_cannot_invite_users(client):
    dealer_id, owner_id, _, _ = await make_dealer_and_owner("Acme", "9999901001")
    r = await client.post(
        "/v1/users",
        headers={"Authorization": f"Bearer {token_for(owner_id, 'owner', dealer_id)}"},
        json={"name": "Sales", "phone": "9999901000", "role": "sales"},
    )
    sales_token = token_for(r.json()["id"], "sales", dealer_id)
    r = await client.post(
        "/v1/users",
        headers={"Authorization": f"Bearer {sales_token}"},
        json={"name": "New Staff", "phone": "9999901002", "role": "sales"},
    )
    assert r.status_code == 403


@pytest.mark.asyncio
async def test_owner_can_invite_user(client):
    dealer_id, owner_id, _, _ = await make_dealer_and_owner("Acme", "9999901003")
    owner_token = token_for(owner_id, "owner", dealer_id)
    r = await client.post(
        "/v1/users",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"name": "Ramesh", "phone": "9999901004", "role": "sales"},
    )
    assert r.status_code == 201
    assert r.json()["role"] == "sales"


@pytest.mark.asyncio
async def test_owner_cannot_create_platform_admin(client):
    dealer_id, owner_id, _, _ = await make_dealer_and_owner("Acme", "9999901005")
    owner_token = token_for(owner_id, "owner", dealer_id)
    r = await client.post(
        "/v1/users",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"name": "X", "phone": "9999901006", "role": "platform_admin"},
    )
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_token_for_unknown_user_is_rejected(client):
    dealer_id, _, _, _ = await make_dealer_and_owner("Acme", "9999901007")
    fake = token_for("00000000-0000-0000-0000-000000000001", "owner", dealer_id)
    r = await client.get("/v1/users", headers={"Authorization": f"Bearer {fake}"})
    assert r.status_code == 401 and r.json()["detail"] == "user_inactive"
