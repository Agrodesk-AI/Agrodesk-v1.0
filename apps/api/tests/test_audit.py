"""Staff token revocation (deactivate / role change / sign-out-everywhere) + append-only audit."""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core.db import SessionLocal
from app.security.jwt import create_access_token, create_refresh_token
from tests.test_service_dues import _due, _job, _world
from tests.test_stock import _stock


def _h(tok: str) -> dict:
    return {"Authorization": f"Bearer {tok}"}


async def _audit(client, h, category="all") -> list[dict]:
    r = await client.get(f"/v1/audit?category={category}", headers=h)
    assert r.status_code == 200, r.text
    return r.json()


@pytest.mark.asyncio
async def test_deactivate_and_role_change_revoke_tokens_now(client):
    w = await _world(client)
    assert (await client.get("/v1/tasks/today", headers=w["hs"])).status_code == 200

    r = await client.patch(f"/v1/users/{w['sales']}", headers=w["h"], json={"active": False})
    assert r.status_code == 200, r.text
    r = await client.get("/v1/tasks/today", headers=w["hs"])
    assert r.status_code == 401 and r.json()["detail"] == "user_inactive"

    # Role change: the old token (old role, tv 0) dies; a fresh one (tv 1) works.
    r = await client.patch(f"/v1/users/{w['mech']}", headers=w["h"], json={"role": "sales"})
    assert r.status_code == 200
    r = await client.get("/v1/tasks/today", headers=w["hm"])
    assert r.status_code == 401 and r.json()["detail"] == "token_revoked"
    fresh = create_access_token(w["mech"], "sales", w["dealer"], token_version=1)
    assert (await client.get("/v1/tasks/today", headers=_h(fresh))).status_code == 200

    # Rename alone keeps sessions.
    await client.patch(f"/v1/users/{w['rec']}", headers=w["h"], json={"name": "Rahul D"})
    assert (await client.get("/v1/tasks/today", headers=w["hr"])).status_code == 200


@pytest.mark.asyncio
async def test_sign_out_everywhere_and_refresh(client):
    w = await _world(client)
    refresh = create_refresh_token(w["sales"])
    r = await client.post(f"/v1/users/{w['sales']}/sign-out", headers=w["h"])
    assert r.status_code == 200
    assert (await client.get("/v1/tasks/today", headers=w["hs"])).status_code == 401
    r = await client.post("/v1/auth/refresh", json={"refresh_token": refresh})
    assert r.status_code == 401 and r.json()["detail"] == "token_revoked"
    r = await client.post(
        "/v1/auth/refresh",
        json={"refresh_token": create_refresh_token(w["sales"], token_version=1)},
    )
    assert r.status_code == 200, r.text

    # Self sign-out of all devices.
    assert (await client.post("/v1/auth/sign-out-all", headers=w["hr"])).status_code == 204
    assert (await client.get("/v1/tasks/today", headers=w["hr"])).status_code == 401
    # Not for other dealers' staff.
    b = await _world(client, 2)
    assert (await client.post(f"/v1/users/{w['mech']}/sign-out", headers=b["h"])).status_code == 404

    acts = [a["action"] for a in await _audit(client, w["h"], "team")]
    assert acts.count("user.sessions_revoked") == 2


@pytest.mark.asyncio
async def test_audit_records_sensitive_changes(client):
    w = await _world(client)
    # team
    await client.patch(f"/v1/users/{w['sales']}", headers=w["h"], json={"role": "service"})
    # stock price + purchase price + sell
    item = await _stock(client, w["h"])
    await client.patch(
        f"/v1/stock/{item['id']}",
        headers=w["h"],
        json={"asking_price": "410000", "purchase_price": "350000"},
    )
    await client.post(
        f"/v1/stock/{item['id']}/sell",
        headers=w["h"],
        json={
            "customer": {"name": "Buyer", "phone": "9813300001"},
            "sold_price": "405000",
            "amount_received": "400000",
        },
    )
    # job discount
    job = await _job(client, w["hm"])
    await client.post(
        f"/v1/service/jobs/{job['id']}/lines",
        headers=w["hm"],
        json={"kind": "part", "description": "Filter", "qty": "1", "unit_price": "900"},
    )
    await client.patch(
        f"/v1/service/jobs/{job['id']}", headers=w["hm"], json={"discount_amount": "100"}
    )
    # dues payment + write-off
    due = await _due(client, w["h"])
    await client.post(
        f"/v1/dues/{due['id']}/payments", headers=w["hr"], json={"amount": "1000", "mode": "upi"}
    )
    await client.post(
        f"/v1/dues/{due['id']}/write-off", headers=w["h"], json={"reason": "Settled verbally"}
    )
    # settings
    await client.put(
        "/v1/dealer/brief-settings", headers=w["h"], json={"enabled": False, "time": "07:30"}
    )

    rows = await _audit(client, w["h"])
    acts = [r["action"] for r in rows]
    for a in (
        "user.update",
        "stock.price",
        "stock.purchase_price",
        "stock.sell",
        "job.discount",
        "due.payment",
        "due.write_off",
        "dealer.brief_settings",
    ):
        assert a in acts, a
    assert acts[0] == "dealer.brief_settings"  # newest first

    role = next(r for r in rows if r["action"] == "user.update")
    assert role["changes"] == {"role": ["sales", "service"]} and role["actor_role"] == "owner"
    price = next(r for r in rows if r["action"] == "stock.price")
    assert price["changes"] == {"asking_price": ["425000.00", "410000.00"]}
    disc = next(r for r in rows if r["action"] == "job.discount")
    assert disc["changes"] == {"discount": ["0.00", "100.00"]} and disc["actor_name"] == "Mechanic"
    pay = next(r for r in rows if r["action"] == "due.payment")
    assert pay["changes"]["amount"] == [None, "1000.00"]

    money = {r["action"] for r in await _audit(client, w["h"], "money")}
    assert money == {"stock.price", "stock.sell", "job.discount", "due.payment", "due.write_off"}

    # Owner only, own dealer only.
    assert (await client.get("/v1/audit", headers=w["hs"])).status_code in (401, 403)
    b = await _world(client, 2)
    b_rows = await _audit(client, b["h"])
    assert {r["action"] for r in b_rows} == {"user.invite"}  # only B's own setup
    assert not {r["id"] for r in b_rows} & {r["id"] for r in rows}


@pytest.mark.asyncio
async def test_audit_log_is_append_only_for_app_role(client):
    w = await _world(client)
    await client.post(f"/v1/users/{w['sales']}/sign-out", headers=w["h"])
    for sql in ("UPDATE audit_log SET action = 'x'", "DELETE FROM audit_log"):
        async with SessionLocal() as s:
            with pytest.raises(DBAPIError, match="permission denied"):
                async with s.begin():
                    await s.execute(text("SELECT set_config('app.is_platform_admin','true',true)"))
                    await s.execute(text(sql))
