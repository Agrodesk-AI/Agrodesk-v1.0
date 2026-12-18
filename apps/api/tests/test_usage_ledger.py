from uuid import UUID

import pytest
from packages.channels.whatsapp.factory import reset_provider
from packages.channels.whatsapp.fake import FakeWhatsAppProvider
from sqlalchemy import select, update
from sqlalchemy.exc import DBAPIError

from app.core.db import SessionLocal
from app.models import UsageLedger
from app.security.tenant import set_tenant_context
from app.services import outbox_service, usage_ledger, usage_service
from tests._helpers import make_dealer_and_owner, token_for


@pytest.mark.asyncio
async def test_whatsapp_limits_and_dealer_usage_are_tenant_scoped(client, monkeypatch):
    async def legacy_summary(*_args):
        return {"period": "test", "counters": {}, "features": {}}

    monkeypatch.setattr(usage_service, "get_usage_summary", legacy_summary)
    reset_provider()
    FakeWhatsAppProvider.sent.clear()
    a, owner_a, _, _ = await make_dealer_and_owner("A", "9007000101")
    b, owner_b, _, _ = await make_dealer_and_owner("B", "9007000102")
    headers_a = {"Authorization": f"Bearer {token_for(owner_a, 'owner', a)}"}
    headers_b = {"Authorization": f"Bearer {token_for(owner_b, 'owner', b)}"}
    month = usage_ledger.current_month()

    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
        s.add(
            UsageLedger(
                dealer_id=UUID(a),
                month=month,
                type="wa_messages",
                quantity=0,
                limit_soft=1,
                limit_hard=2,
            )
        )
        await outbox_service.enqueue_to_user(
            s,
            dealer_id=UUID(a),
            user_id=UUID(owner_a),
            template_name="lead_first_touch",
            template_vars={"name": "Team"},
            idempotency_key="ledger-1",
        )

    assert (await outbox_service.process_pending())["sent"] == 1
    dashboard = await client.get("/v1/dealer/dashboard", headers=headers_a)
    assert dashboard.status_code == 200, dashboard.text
    status = dashboard.json()["usage"]["wa_messages"]
    assert status["quantity"] == 1 and status["soft_limit_reached"]
    assert not status["hard_limit_reached"]

    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
        for dealer, owner, key in [
            (a, owner_a, "ledger-2"),
            (a, owner_a, "ledger-3"),
            (b, owner_b, "ledger-4"),
        ]:
            await outbox_service.enqueue_to_user(
                s,
                dealer_id=UUID(dealer),
                user_id=UUID(owner),
                template_name="lead_first_touch",
                template_vars={"name": "Team"},
                idempotency_key=key,
            )

    result = await outbox_service.process_pending()
    assert result["sent"] == 2 and result["rejected"] == 1
    assert len(FakeWhatsAppProvider.sent) == 3
    assert (await outbox_service.process_pending())["sent"] == 0
    for headers, count, cap in [(headers_a, 2, 2), (headers_b, 1, None)]:
        response = await client.get("/v1/dealer/usage", headers=headers)
        assert response.status_code == 200, response.text
        metric = response.json()["ledger"]["wa_messages"]
        assert metric["quantity"] == count and metric["limit_hard"] == cap
        assert metric["hard_limit_reached"] == (cap is not None)

    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=b, is_platform_admin=False)
        assert (await s.scalars(select(UsageLedger.dealer_id))).all() == [UUID(b)]
        result = await s.execute(
            update(UsageLedger).where(UsageLedger.dealer_id == UUID(a)).values(quantity=0)
        )
        assert result.rowcount == 0
        with pytest.raises(DBAPIError):
            async with s.begin_nested():
                s.add(UsageLedger(dealer_id=UUID(a), month=month, type="agent_tokens", quantity=0))
                await s.flush()


@pytest.mark.asyncio
async def test_kb_storage_checks_utf8_bytes_and_releases_on_delete(client):
    dealer, owner, _, _ = await make_dealer_and_owner("A", "9007000103")
    headers = {"Authorization": f"Bearer {token_for(owner, 'owner', dealer)}"}
    content = "शेती"
    size = len(content.encode("utf-8"))
    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=dealer, is_platform_admin=False)
        s.add(
            UsageLedger(
                dealer_id=UUID(dealer),
                month=usage_ledger.current_month(),
                type="kb_storage",
                quantity=0,
                limit_hard=size,
            )
        )

    for status in [201, 429]:
        response = await client.post(
            "/v1/kb/documents", headers=headers, json={"title": "Tractors", "body": content}
        )
        assert response.status_code == status, response.text
        if status == 201:
            document_id = response.json()["document"]["id"]
    assert (
        await client.delete(f"/v1/kb/documents/{document_id}", headers=headers)
    ).status_code == 204
    response = await client.post(
        "/v1/kb/documents", headers=headers, json={"title": "Tractors", "body": content}
    )
    assert response.status_code == 201, response.text
