"""Used stock: lifecycle, roles, sale -> due, photos (hygiene, signed URLs)."""

import io
from datetime import timedelta

import pytest
from PIL import Image

from app.core import media
from app.core.config import settings
from app.services.service_job_service import today_ist
from tests._helpers import make_dealer_and_owner, token_for


@pytest.fixture(autouse=True)
def media_tmp(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "media_dir", str(tmp_path))
    media.get_storage.cache_clear()
    yield tmp_path
    media.get_storage.cache_clear()


def _hdr(user_id: str, role: str, dealer_id: str) -> dict:
    return {"Authorization": f"Bearer {token_for(user_id, role, dealer_id)}"}


async def _world(client, n: int = 1) -> dict:
    dealer, owner, _, _ = await make_dealer_and_owner(f"D{n}", f"94{n:02d}000001")
    h = _hdr(owner, "owner", dealer)
    users = {}
    for i, role in enumerate(("sales", "service", "recovery"), start=2):
        r = await client.post(
            "/v1/users",
            headers=h,
            json={"name": role.title(), "phone": f"94{n:02d}00000{i}", "role": role},
        )
        users[role] = r.json()["id"]
    return {
        "dealer": dealer,
        "owner": owner,
        "h": h,
        **users,
        "hs": _hdr(users["sales"], "sales", dealer),
        "hm": _hdr(users["service"], "service", dealer),
    }


async def _stock(client, h, **kw) -> dict:
    body = {
        "kind": "tractor",
        "brand": "Mahindra",
        "model": "575 DI",
        "year": 2017,
        "hours": 4200,
        "hp": 47,
        "registration_no": "mh15 ab 1234",
        "condition": "good",
        "asking_price": "425000",
        "purchase_price": "360000",
    }
    body.update(kw)
    r = await client.post("/v1/stock", headers=h, json=body)
    assert r.status_code == 201, r.text
    return r.json()


def _jpeg(w=3000, h=2000, exif_gps=True) -> bytes:
    im = Image.new("RGB", (w, h), (120, 160, 90))
    out = io.BytesIO()
    if exif_gps:
        exif = Image.Exif()
        exif[0x010F] = "PhoneMaker"  # Make
        exif[0x8825] = {1: "N", 2: (19.0, 59.0, 0.0)}  # GPS IFD
        im.save(out, "JPEG", exif=exif)
    else:
        im.save(out, "JPEG")
    return out.getvalue()


# ------------------------------------------------------------------ lifecycle


@pytest.mark.asyncio
async def test_create_roles_and_purchase_price_privacy(client):
    w = await _world(client)
    s = await _stock(client, w["h"])
    assert s["registration_no"] == "MH15 AB 1234" and s["status"] == "available"
    assert s["purchase_price"] == "360000.00" and s["days_in_stock"] == 0

    # sales sees the stock but never the purchase price, and cannot set it
    seen = (await client.get(f"/v1/stock/{s['id']}", headers=w["hs"])).json()
    assert seen["purchase_price"] is None
    r = await client.patch(f"/v1/stock/{s['id']}", headers=w["hs"], json={"purchase_price": "1"})
    assert r.status_code == 403
    own = await _stock(client, w["hs"], model="Arjun 605", purchase_price="300000")
    assert own["purchase_price"] is None
    got = (await client.get(f"/v1/stock/{own['id']}", headers=w["h"])).json()
    assert got["purchase_price"] is None  # dropped on create by sales

    assert (await client.get("/v1/stock", headers=w["hm"])).status_code == 403
    other = await _world(client, 2)
    assert (await client.get(f"/v1/stock/{s['id']}", headers=other["h"])).status_code == 404
    assert (await client.get("/v1/stock", headers=other["h"])).json() == []

    r = await client.post(
        "/v1/stock",
        headers=w["h"],
        json={
            "brand": "X",
            "model": "Y",
            "asking_price": "1000",
            "acquired_on": (today_ist() + timedelta(days=2)).isoformat(),
        },
    )
    assert r.json()["detail"] == "acquired_in_future"


@pytest.mark.asyncio
async def test_reserve_release_withdraw(client):
    w = await _world(client)
    s = await _stock(client, w["hs"])
    url = f"/v1/stock/{s['id']}"
    cust = {"name": "Ganesh Thorat", "phone": "9876700001"}

    r = await client.post(f"{url}/reserve", headers=w["hs"], json={"customer": cust})
    d = r.json()
    assert d["status"] == "reserved" and d["reserved_customer_name"] == "Ganesh Thorat"
    assert d["reserved_until"] == (today_ist() + timedelta(days=7)).isoformat()
    r = await client.post(f"{url}/reserve", headers=w["hs"], json={"customer": cust})
    assert r.status_code == 409

    r = await client.post(f"{url}/release", headers=w["hs"])
    assert r.json()["status"] == "available" and r.json()["reserved_customer_name"] is None

    r = await client.post(f"{url}/withdraw", headers=w["hs"], json={"reason": "x"})
    assert r.status_code == 422
    r = await client.post(f"{url}/withdraw", headers=w["hs"], json={"reason": "Engine seized"})
    assert r.json()["status"] == "withdrawn"
    open_ = (await client.get("/v1/stock", headers=w["hs"])).json()
    assert open_ == []
    r = await client.post(f"{url}/release", headers=w["hs"])
    assert r.json()["status"] == "available" and r.json()["withdrawn_reason"] is None


@pytest.mark.asyncio
async def test_sell_with_balance_creates_due(client):
    w = await _world(client)
    s = await _stock(client, w["hs"])
    url = f"/v1/stock/{s['id']}/sell"
    cust = {"name": "Vijay More", "phone": "9876700002"}

    r = await client.post(
        url,
        headers=w["hs"],
        json={"customer": cust, "sold_price": "400000", "amount_received": "500000"},
    )
    assert r.json()["detail"] == "received_exceeds_price"
    r = await client.post(
        url,
        headers=w["hs"],
        json={"customer": cust, "sold_price": "400000", "amount_received": "250000"},
    )
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["status"] == "sold" and d["sold_customer_name"] == "Vijay More" and d["due_id"]

    due = (await client.get(f"/v1/dues/{d['due_id']}", headers=w["h"])).json()
    assert due["kind"] == "tractor_balance" and due["balance"] == "150000.00"
    assert due["description"] == "Used Mahindra 575 DI · MH15 AB 1234"
    assert due["assigned_user_id"] == w["recovery"]
    assert due["due_on"] == (today_ist() + timedelta(days=30)).isoformat()

    # sold is final
    assert (
        await client.patch(f"/v1/stock/{s['id']}", headers=w["h"], json={"asking_price": "1"})
    ).status_code == 409
    r = await client.post(f"/v1/stock/{s['id']}/release", headers=w["h"])
    assert r.status_code == 409

    # full payment: no due
    s2 = await _stock(client, w["h"], model="Yuvo 475")
    r = await client.post(
        f"/v1/stock/{s2['id']}/sell",
        headers=w["h"],
        json={"customer": cust, "sold_price": "300000", "amount_received": "300000"},
    )
    assert r.json()["due_id"] is None

    summ = (await client.get("/v1/stock/summary", headers=w["h"])).json()
    assert summ["sold_this_month"] == 2 and summ["sold_value_this_month"] == "700000.00"
    assert summ["available"] == 0


@pytest.mark.asyncio
async def test_summary_ageing(client):
    w = await _world(client)
    old = (today_ist() - timedelta(days=120)).isoformat()
    await _stock(client, w["h"], acquired_on=old)
    await _stock(client, w["h"], model="Arjun 555", asking_price="500000")
    s = (await client.get("/v1/stock/summary", headers=w["h"])).json()
    assert s == {
        "available": 2,
        "reserved": 0,
        "stock_value": "925000.00",
        "aged_90": 1,
        "ageing": {"fresh": 1, "mid": 0, "old": 0, "critical": 1},
        "sold_this_month": 0,
        "sold_value_this_month": "0.00",
    }
    lst = (await client.get("/v1/stock", headers=w["h"])).json()
    assert lst[0]["days_in_stock"] == 120  # oldest first


# ------------------------------------------------------------------ photos


@pytest.mark.asyncio
async def test_photo_upload_is_cleaned_and_signed(client, media_tmp):
    w = await _world(client)
    s = await _stock(client, w["hs"])
    url = f"/v1/stock/{s['id']}/photos"

    r = await client.post(url, headers=w["hs"], files={"file": ("p.jpg", _jpeg(), "image/jpeg")})
    assert r.status_code == 201, r.text
    [photo] = r.json()["photos"]
    assert max(photo["width"], photo["height"]) == settings.media_max_side

    # bytes on disk: re-encoded JPEG with no EXIF (GPS stripped)
    files = list(media_tmp.rglob("*.jpg"))
    assert len(files) == 1
    with Image.open(files[0]) as im:
        assert im.format == "JPEG" and len(im.getexif()) == 0

    # signed URL works without auth; tampering or a wrong key fails
    got = await client.get(photo["url"])
    assert got.status_code == 200 and got.headers["content-type"] == "image/jpeg"
    assert got.content == files[0].read_bytes()
    bad = photo["url"].replace("sig=", "sig=0")
    assert (await client.get(bad)).status_code in (403, 422)
    base, qs = photo["url"].split("?")
    other_key = base.rsplit("/", 1)[0] + "/00000000-0000-0000-0000-000000000000.jpg"
    assert (await client.get(f"{other_key}?{qs}")).status_code == 403


@pytest.mark.asyncio
async def test_photo_rejections_limits_cover_delete(client, media_tmp, monkeypatch):
    w = await _world(client)
    s = await _stock(client, w["h"])
    url = f"/v1/stock/{s['id']}/photos"

    r = await client.post(
        url, headers=w["h"], files={"file": ("x.jpg", b"<?php echo 1; ?>", "image/jpeg")}
    )
    assert r.json()["detail"] == "unsupported_image"
    gif = io.BytesIO()
    Image.new("RGB", (10, 10)).save(gif, "GIF")
    r = await client.post(
        url, headers=w["h"], files={"file": ("x.gif", gif.getvalue(), "image/gif")}
    )
    assert r.json()["detail"] == "unsupported_image"

    monkeypatch.setattr(settings, "stock_max_photos", 2)
    for _ in range(2):
        r = await client.post(
            url, headers=w["h"], files={"file": ("p.jpg", _jpeg(400, 300, False), "image/jpeg")}
        )
        assert r.status_code == 201
    r = await client.post(
        url, headers=w["h"], files={"file": ("p.jpg", _jpeg(400, 300, False), "image/jpeg")}
    )
    assert r.json()["detail"] == "too_many_photos"

    photos = (await client.get(f"/v1/stock/{s['id']}", headers=w["h"])).json()["photos"]
    second = photos[1]["id"]
    r = await client.post(f"{url}/{second}/cover", headers=w["h"])
    assert r.json()["photos"][0]["id"] == second

    r = await client.delete(f"{url}/{second}", headers=w["h"])
    assert [p["id"] for p in r.json()["photos"]] == [photos[0]["id"]]
    assert len(list(media_tmp.rglob("*.jpg"))) == 1

    other = await _world(client, 2)
    r = await client.delete(f"{url}/{photos[0]['id']}", headers=other["h"])
    assert r.status_code == 404


def test_storage_rejects_traversal(media_tmp):
    st = media.get_storage()
    for key in ("../x.jpg", "a/../../etc/passwd", "x.jpg"):
        with pytest.raises(media.MediaError):
            st.put(key, b"1")
