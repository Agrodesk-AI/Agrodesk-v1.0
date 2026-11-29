"""Nightly housekeeping (reservation expiry, orphan media sweep) + attention counts."""

import os
import time
import uuid
from pathlib import Path

import pytest
from sqlalchemy import text

from app.core.db import SessionLocal
from app.models import LeadEvent, UsedStock
from app.services import brief_service, maintenance_service
from tests._helpers import future
from tests.test_agent import _admin, _fetch
from tests.test_stock import _jpeg, _stock, _world, media_tmp  # noqa: F401 (fixture)


async def _sql(q: str, **kw):
    async with SessionLocal() as s, s.begin():
        await _admin(s)
        await s.execute(text(q), kw)


@pytest.mark.asyncio
async def test_expired_reservations_release_and_note_lead(client):
    w = await _world(client)
    old = await _stock(client, w["h"])
    fresh = await _stock(client, w["h"], model="Arjun 605", registration_no=None)
    r = await client.post(
        "/v1/leads",
        headers=w["hs"],
        json={
            "name": "Ramesh",
            "phone": "9813000001",
            "source": "walk_in",
            "next_action_at": future(),
        },
    )
    customer = r.json()["customer_id"]
    for item in (old, fresh):
        r = await client.post(
            f"/v1/stock/{item['id']}/reserve",
            headers=w["hs"],
            json={"customer": {"customer_id": customer}},
        )
        assert r.status_code == 200, r.text
    await _sql("UPDATE used_stock SET reserved_until = CURRENT_DATE - 2 WHERE id = :i", i=old["id"])

    assert await maintenance_service.expire_reservations() == {"released": 1}
    assert await maintenance_service.expire_reservations() == {"released": 0}  # idempotent
    rows = {str(x.id): x for x in await _fetch(UsedStock)}
    assert rows[old["id"]].status == "available" and rows[old["id"]].reserved_customer_id is None
    assert rows[fresh["id"]].status == "reserved"
    notes = [
        e.payload
        for e in await _fetch(LeadEvent, type="note")
        if e.payload.get("kind") == "stock_reservation_lapsed"
    ]
    assert len(notes) == 1 and notes[0]["stock_id"] == old["id"]


@pytest.mark.asyncio
async def test_orphan_media_sweep(client, media_tmp):  # noqa: F811
    w = await _world(client)
    item = await _stock(client, w["h"])
    r = await client.post(
        f"/v1/stock/{item['id']}/photos",
        headers=w["h"],
        files={"file": ("a.jpg", _jpeg(exif_gps=False), "image/jpeg")},
    )
    assert r.status_code == 201, r.text
    root = Path(media_tmp)
    dealer_dir = root / w["dealer"]
    known = next(dealer_dir.glob("*.jpg"))

    day_old = time.time() - 2 * 86400
    orphan_old = dealer_dir / f"{uuid.uuid4()}.jpg"
    orphan_young = dealer_dir / f"{uuid.uuid4()}.jpg"
    stale_tmp = dealer_dir / f"{uuid.uuid4()}.tmp"
    for p in (orphan_old, orphan_young, stale_tmp):
        p.write_bytes(b"x")
    for p in (orphan_old, stale_tmp, known):
        os.utime(p, (day_old, day_old))

    res = await maintenance_service.sweep_orphan_media()
    assert res == {"deleted": 1, "tmp_deleted": 1, "kept_young": 1, "missing_files": 0}
    assert known.exists() and orphan_young.exists()
    assert not orphan_old.exists() and not stale_tmp.exists()

    known.unlink()  # a row whose file vanished is reported, never auto-deleted
    res = await maintenance_service.sweep_orphan_media()
    assert res["missing_files"] == 1 and res["deleted"] == 0


@pytest.mark.asyncio
async def test_attention_on_dashboard_and_brief(client):
    w = await _world(client)
    await _stock(client, w["h"], acquired_on="2026-01-01")  # aged
    await _stock(client, w["h"], model="Arjun 605", registration_no=None)
    r = await client.post(
        "/v1/leads",
        headers=w["hs"],
        json={
            "name": "Sunil",
            "phone": "9813000002",
            "source": "walk_in",
            "next_action_at": future(),
        },
    )
    await _sql("UPDATE leads SET needs_human = true WHERE id = :i", i=r.json()["id"])

    r = await client.get("/v1/dealer/dashboard", headers=w["h"])
    assert r.status_code == 200, r.text
    att = r.json()["attention"]
    assert att["handoffs"] == 1 and att["aged_stock"] == 1
    assert att["jobs_ready"] == 0 and att["dues_overdue"] == 0 and att["dues_overdue_amount"] == "0"

    r = await client.get("/v1/dealer/brief/preview", headers=w["h"])
    p = r.json()
    assert p["language"] == "mr"  # dealer default language
    assert p["template_vars"]["10"] == "1 WhatsApp चॅट · 1 ट्रॅक्टर 90+ दिवस"
    assert "लक्ष द्या: 1 WhatsApp चॅट" in p["text"]


def test_attention_text_trims_and_all_clear():
    att = maintenance_service.Attention(
        handoffs=12,
        aged_stock=7,
        stock_opens_24h=4,
        jobs_ready=3,
        dues_overdue=25,
        dues_overdue_amount=0,
    )
    s = brief_service.attention_text(att, "en")
    assert s.startswith("12 WhatsApp chats · 3 jobs ready · 25 dues overdue") and len(s) <= 60
    zero = maintenance_service.Attention(0, 0, 0, 0, 0, 0)
    assert brief_service.attention_text(zero, "mr") == "सर्व ठीक"
