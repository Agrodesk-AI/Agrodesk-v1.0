import hmac
import logging

from fastapi import APIRouter, HTTPException, Query, Request, status
from fastapi.responses import PlainTextResponse
from packages.channels.whatsapp import get_provider
from packages.channels.whatsapp.gupshup import GupshupProvider

from app.core import pubsub
from app.core.config import settings
from app.core.db import SessionLocal
from app.security.tenant import set_tenant_context
from app.services import message_service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/v1/webhooks", tags=["webhooks"])


@router.get("/whatsapp", response_class=PlainTextResponse)
async def verify_whatsapp_webhook(
    mode: str = Query("", alias="hub.mode"),
    token: str = Query("", alias="hub.verify_token"),
    challenge: str = Query("", alias="hub.challenge"),
) -> str:
    """Meta calls this once when the webhook URL is saved; echo the challenge to confirm."""
    expected = settings.whatsapp_verify_token
    token_ok = bool(expected) and hmac.compare_digest(token.encode(), expected.encode())
    if mode != "subscribe" or not token_ok:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "bad_verify_token")
    return challenge


@router.post("/whatsapp")
async def whatsapp_webhook(request: Request) -> dict:
    provider = get_provider()
    body = await request.body()
    headers = {k.lower(): v for k, v in request.headers.items()}
    if not provider.verify_signature(headers, body):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "bad_signature")

    events = provider.parse_webhook(body)
    processed = 0
    duplicates = 0
    status_updates = 0
    unknown_dealer = 0
    new_message_ids: list[str] = []
    notified_dealers: set[str] = set()
    async with SessionLocal() as session, session.begin():
        # Start as platform admin so we can look up the dealer.
        await set_tenant_context(session, dealer_id=None, is_platform_admin=True)
        for ev in events:
            if ev.kind == "status":
                ok = await message_service.record_status(session, ev)
                if ok:
                    status_updates += 1
                continue
            # kind == "message"
            dealer = await message_service.resolve_dealer_by_number(session, ev.to_phone)
            if dealer is None:
                unknown_dealer += 1
                continue
            msg = await message_service.record_inbound_message(session, dealer, ev)
            if msg is None:
                duplicates += 1
            else:
                processed += 1
                new_message_ids.append(str(msg.id))
                notified_dealers.add(str(dealer.id))
            # Reset context for the next event's platform-admin lookup
            await set_tenant_context(session, dealer_id=None, is_platform_admin=True)

    # Dispatch only after commit so the worker can see the rows. If the broker is down the
    # webhook still succeeds; the beat sweep picks the messages up within a minute.
    if settings.agent_enqueue:
        from app.jobs.agent import run_agent

        for mid in new_message_ids:
            try:
                run_agent.delay(mid)
            except Exception:
                logger.warning("agent dispatch failed for message %s", mid, exc_info=True)

    # Push real-time refresh to any open inbox WebSocket for affected dealers.
    for did in notified_dealers:
        await pubsub.notify_inbox(did)

    return {
        "ok": True,
        "processed": processed,
        "duplicates": duplicates,
        "status_updates": status_updates,
        "unknown_dealer": unknown_dealer,
    }


@router.post("/gupshup")
async def gupshup_webhook(request: Request) -> dict:
    """Gupshup BSP webhook — inbound messages + delivery reports."""
    # Gupshup webhook uses a platform-level provider for signature + parse
    provider = GupshupProvider(
        app_name="agrodesk",
        api_key="",
        source_phone="",
        webhook_secret=settings.gupshup_webhook_secret,
    )
    body = await request.body()
    headers = {k.lower(): v for k, v in request.headers.items()}
    if not settings.gupshup_webhook_secret or not provider.verify_signature(headers, body):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "bad_signature")

    events = provider.parse_webhook(body)
    processed = 0
    duplicates = 0
    status_updates = 0
    unknown_dealer = 0
    new_message_ids: list[str] = []
    notified_dealers: set[str] = set()
    async with SessionLocal() as session, session.begin():
        await set_tenant_context(session, dealer_id=None, is_platform_admin=True)
        for ev in events:
            if ev.kind == "status":
                ok = await message_service.record_status(session, ev)
                if ok:
                    status_updates += 1
                continue
            dealer = await message_service.resolve_dealer_by_number(session, ev.to_phone)
            if dealer is None:
                unknown_dealer += 1
                continue
            msg = await message_service.record_inbound_message(session, dealer, ev)
            if msg is None:
                duplicates += 1
            else:
                processed += 1
                new_message_ids.append(str(msg.id))
                notified_dealers.add(str(dealer.id))
            await set_tenant_context(session, dealer_id=None, is_platform_admin=True)

    if settings.agent_enqueue:
        from app.jobs.agent import run_agent

        for mid in new_message_ids:
            try:
                run_agent.delay(mid)
            except Exception:
                logger.warning("agent dispatch failed for message %s", mid, exc_info=True)

    for did in notified_dealers:
        await pubsub.notify_inbox(did)

    return {
        "ok": True,
        "processed": processed,
        "duplicates": duplicates,
        "status_updates": status_updates,
        "unknown_dealer": unknown_dealer,
    }
