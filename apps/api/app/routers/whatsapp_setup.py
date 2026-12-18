"""Dealer WhatsApp setup — config, BYOWABA connect/disconnect, test message."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from packages.channels.whatsapp.factory import get_dealer_provider
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps.auth import get_current_user
from app.deps.db import get_session_tenant
from app.models.dealer import Dealer
from app.schemas.whatsapp import ByowabaCredentialsIn, TestMessageIn, WhatsAppConfigOut

router = APIRouter(prefix="/v1/dealer/whatsapp", tags=["whatsapp-setup"])


@router.get("/config", response_model=WhatsAppConfigOut)
async def get_wa_config(
    principal: dict = Depends(get_current_user),
    session: AsyncSession = Depends(get_session_tenant),
):
    """Current WhatsApp config for this dealer."""
    dealer = await session.get(Dealer, principal["dealer_id"])
    if not dealer:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "dealer_not_found")
    return WhatsAppConfigOut(
        wa_provider=dealer.wa_provider or "agrodesk",
        gupshup_app_id=dealer.gupshup_app_id,
        waba_id=dealer.waba_id,
        waba_phone_number_id=dealer.waba_phone_number_id,
        whatsapp_number=dealer.whatsapp_number,
    )


@router.post("/save-byowaba")
async def save_byowaba(
    body: ByowabaCredentialsIn,
    principal: dict = Depends(get_current_user),
    session: AsyncSession = Depends(get_session_tenant),
):
    """Store BYOWABA credentials after Gupshup embedded signup."""
    dealer = await session.get(Dealer, principal["dealer_id"])
    if not dealer:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "dealer_not_found")
    dealer.wa_provider = "byowaba"
    dealer.gupshup_app_id = body.gupshup_app_id
    dealer.gupshup_api_key = body.gupshup_api_key
    dealer.waba_id = body.waba_id
    dealer.waba_phone_number_id = body.waba_phone_number_id
    return {"status": "connected", "wa_provider": "byowaba"}


@router.post("/disconnect")
async def disconnect_byowaba(
    principal: dict = Depends(get_current_user),
    session: AsyncSession = Depends(get_session_tenant),
):
    """Revert to Agrodesk default WhatsApp."""
    dealer = await session.get(Dealer, principal["dealer_id"])
    if not dealer:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "dealer_not_found")
    dealer.wa_provider = "agrodesk"
    dealer.gupshup_app_id = None
    dealer.gupshup_api_key = None
    dealer.waba_id = None
    dealer.waba_phone_number_id = None
    return {"status": "disconnected", "wa_provider": "agrodesk"}


@router.post("/test")
async def send_test_message(
    body: TestMessageIn,
    principal: dict = Depends(get_current_user),
    session: AsyncSession = Depends(get_session_tenant),
):
    """Send test message to verify WA connection works."""
    dealer = await session.get(Dealer, principal["dealer_id"])
    if not dealer:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "dealer_not_found")
    provider = get_dealer_provider(
        gupshup_app_id=dealer.gupshup_app_id,
        gupshup_api_key=dealer.gupshup_api_key,
        waba_phone_number_id=dealer.waba_phone_number_id,
    )
    result = await provider.send_session(
        to_phone=body.to_phone,
        from_phone=dealer.whatsapp_number or "",
        body=body.message,
        idempotency_key=f"test-{uuid.uuid4()}",
    )
    return {"status": "sent", "message_id": result.provider_message_id}
