import asyncio
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from packages.channels.whatsapp.factory import reset_provider
from packages.channels.whatsapp.fake import FakeWhatsAppProvider
from sqlalchemy import select, update

from app.core.config import settings
from app.core.db import SessionLocal
from app.models import Customer, OutboxItem, UsedStock
from app.security.tenant import set_tenant_context
from app.services import dada_service, outbox_service
from tests.test_dashboard import _lead
from tests.test_outbox import _make_session_conversation
from tests.test_stock import _stock, _world


async def set_whatsapp_consent(customer_id: str, granted: bool) -> None:
    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
        customer = await s.get(Customer, UUID(customer_id))
        assert customer is not None
        customer.consent_whatsapp = granted


async def notifications(dealer_id: str) -> list[OutboxItem]:
    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=dealer_id, is_platform_admin=False)
        rows = await s.scalars(
            select(OutboxItem).where(OutboxItem.idempotency_key.startswith("dada:"))
        )
        return list(rows)


@pytest.mark.asyncio
async def test_dada_stock_matches_respect_tenant_consent_and_weekly_cap(client):
    reset_provider()
    FakeWhatsAppProvider.sent.clear()
    a = await _world(client)
    b = await _world(client, 2)
    match = await _lead(client, a["h"], "9876100411", model_interest="Mahindra 575 DI 47 HP")
    no_consent = await _lead(client, a["h"], "9876100412", model_interest="Mahindra 575 DI 47 HP")
    off_model = await _lead(client, a["h"], "9876100413", model_interest="John Deere 75 HP")
    outside_tenant = await _lead(
        client, b["h"], "9876100414", model_interest="Mahindra 575 DI 47 HP"
    )
    for lead in (match, off_model, outside_tenant):
        await set_whatsapp_consent(lead["customer_id"], True)
    for dealer, lead in ((a, match), (a, no_consent), (a, off_model), (b, outside_tenant)):
        await _make_session_conversation(dealer["dealer"], lead["customer_id"])

    available = await asyncio.gather(
        *(_stock(client, a["h"], registration_no=f"TEST {i}") for i in range(4))
    )
    rows = await notifications(a["dealer"])
    assert len(rows) == 3
    assert {str(row.lead_id) for row in rows} == {match["id"]}
    assert all(row.kind == "wa_session" and "₹" not in row.payload["body"] for row in rows)
    assert await notifications(b["dealer"]) == []

    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=a["dealer"], is_platform_admin=False)
        stock = await s.get(UsedStock, UUID(available[0]["id"]))
        assert stock is not None
        assert await dada_service.queue_matches(s, stock) == 0
    assert (await outbox_service.process_pending())["sent"] == 3
    assert len(FakeWhatsAppProvider.sent) == 3
    assert {row.status for row in await notifications(a["dealer"])} == {"sent"}
    await _stock(client, a["h"], registration_no="TEST after send")
    assert len(await notifications(a["dealer"])) == 3

    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=a["dealer"], is_platform_admin=False)
        await s.execute(
            update(OutboxItem)
            .where(OutboxItem.idempotency_key.startswith("dada:"))
            .values(updated_at=datetime.now(UTC) - timedelta(days=8))
        )
    await _stock(client, a["h"], registration_no="TEST new window")
    assert len(await notifications(a["dealer"])) == 4


@pytest.mark.asyncio
async def test_dada_rechecks_consent_before_sending_a_template(client, monkeypatch):
    reset_provider()
    FakeWhatsAppProvider.sent.clear()
    dealer = await _world(client)
    lead = await _lead(client, dealer["h"], "9876100415", model_interest="Mahindra 575 DI 47 HP")
    await set_whatsapp_consent(lead["customer_id"], True)
    await _stock(client, dealer["h"], registration_no="TEST no template")
    assert await notifications(dealer["dealer"]) == []

    monkeypatch.setattr(settings, "dada_stock_template", "approved_dada_stock_test")
    await _stock(client, dealer["h"], registration_no="TEST queued")
    [queued] = await notifications(dealer["dealer"])
    assert queued.kind == "wa_template" and queued.status == "pending"
    assert set(queued.payload["template_vars"]) == {"item", "url"}
    await set_whatsapp_consent(lead["customer_id"], False)
    assert (await outbox_service.process_pending())["rejected"] == 1
    [rejected] = await notifications(dealer["dealer"])
    assert rejected.last_error == "no_whatsapp_consent"
    assert FakeWhatsAppProvider.sent == []
