"""Admin list endpoints backing the admin console: dealers, rental disputes."""

from datetime import UTC, date, datetime, timedelta

import pytest

from app.core.db import SessionLocal
from app.models import Dealer, DealerServiceArea, EquipmentListing, RentalBooking
from app.security.tenant import set_tenant_context
from tests._helpers import make_dealer_and_owner, make_platform_admin, token_for
from tests.test_farmer import _seed_locations
from tests.test_trust import _quick_farmer

NIPHAD, SINNAR = 904101, 904102


async def _admin_h():
    admin_id, _ = await make_platform_admin("9555000090")
    return {"Authorization": f"Bearer {token_for(admin_id, 'platform_admin', None)}"}


@pytest.mark.asyncio
async def test_admin_dealer_list(client):
    await _seed_locations()
    d1, owner1, _, _ = await make_dealer_and_owner("Alpha Tractors", "9555000001", "Anil")
    d2, _, _, _ = await make_dealer_and_owner("Beta Motors", "9555000002", "Bina")
    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
        (await s.get(Dealer, d1)).verified_at = datetime.now(UTC)
        s.add(DealerServiceArea(dealer_id=d1, tehsil_id=NIPHAD, is_home=True))
        s.add(DealerServiceArea(dealer_id=d1, tehsil_id=SINNAR, is_home=False))
    admin = await _admin_h()

    rows = (await client.get("/v1/admin/dealers", headers=admin)).json()
    assert [r["name"] for r in rows] == ["Beta Motors", "Alpha Tractors"]  # unverified first
    alpha = rows[1]
    assert alpha["home_tehsil"] == "Niphad" and alpha["service_tehsils"] == ["Niphad", "Sinnar"]
    assert alpha["owner_name"] == "Anil" and alpha["owner_phone"] == "+919555000001"
    assert alpha["verified_at"] and alpha["routed_30d"] == 0

    no = (await client.get("/v1/admin/dealers", params={"verified": "no"}, headers=admin)).json()
    assert [r["name"] for r in no] == ["Beta Motors"]

    owner_h = {"Authorization": f"Bearer {token_for(owner1, 'owner', d1)}"}
    assert (await client.get("/v1/admin/dealers", headers=owner_h)).status_code == 403


@pytest.mark.asyncio
async def test_admin_dispute_list(client):
    await _seed_locations()
    o = await _quick_farmer("9555000011", "Owner")
    r = await _quick_farmer("9555000012", "Renter")
    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
        lst = EquipmentListing(
            owner_farmer_id=o,
            owner_name="Owner",
            tehsil_id=NIPHAD,
            kind="tractor",
            title="575 DI",
            rate_paise=50000,
            rate_unit="hour",
            status="active",
        )
        s.add(lst)
        await s.flush()
        d = date.today() - timedelta(days=3)
        s.add(
            RentalBooking(
                listing_id=lst.id,
                owner_farmer_id=o,
                renter_farmer_id=r,
                owner_name="Owner",
                renter_name="Renter",
                start_date=d,
                end_date=d,
                state="disputed",
                dispute_reason="Hydraulics failed",
            )
        )
        s.add(
            RentalBooking(
                listing_id=lst.id,
                owner_farmer_id=o,
                renter_farmer_id=r,
                owner_name="Owner",
                renter_name="Renter",
                start_date=d,
                end_date=d,
                state="rated",
            )
        )
    admin = await _admin_h()
    rows = (await client.get("/v1/admin/rentals/bookings", headers=admin)).json()
    assert len(rows) == 1
    assert rows[0]["listing_title"] == "575 DI" and rows[0]["dispute_reason"] == "Hydraulics failed"
    assert rows[0]["events"] == []

    r2 = await client.post(
        f"/v1/admin/rentals/bookings/{rows[0]['id']}/resolve",
        json={"resolution": "Owner refunds half"},
        headers=admin,
    )
    assert r2.json()["state"] == "resolved"
    assert (await client.get("/v1/admin/rentals/bookings", headers=admin)).json() == []
    resolved = (
        await client.get("/v1/admin/rentals/bookings", params={"state": "resolved"}, headers=admin)
    ).json()
    assert resolved[0]["resolution"] == "Owner refunds half"
