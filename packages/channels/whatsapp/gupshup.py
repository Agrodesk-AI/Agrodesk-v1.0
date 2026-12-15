"""Gupshup BSP provider — sends via enterprise.smsgupshup.com."""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
from datetime import UTC, datetime

import httpx

from packages.channels.whatsapp.base import (
    InboundEvent,
    OptOutError,
    ProviderError,
    ProviderResult,
)

log = logging.getLogger("whatsapp.gupshup")

GUPSHUP_API = "https://api.gupshup.io/wa/api/v1"
GUPSHUP_PARTNER_API = "https://partner.gupshup.io/partner/api/v1"


class GupshupProvider:
    """Gupshup WhatsApp BSP — single-dealer or multi-tenant."""

    name = "gupshup"

    def __init__(
        self,
        *,
        app_name: str,
        api_key: str,
        source_phone: str,
        webhook_secret: str = "",
    ) -> None:
        self._app_name = app_name
        self._api_key = api_key
        self._source = source_phone
        self._secret = webhook_secret.encode() if webhook_secret else b""
        self._client = httpx.AsyncClient(
            headers={"apikey": api_key},
            timeout=30.0,
        )

    # --- send helpers ---

    async def _post_msg(
        self, channel: str, destination: str, message: dict, idempotency_key: str
    ) -> ProviderResult:
        """POST to Gupshup messaging endpoint."""
        payload = {
            "channel": channel,
            "source": self._source,
            "destination": destination,
            "message": json.dumps(message),
            "src.name": self._app_name,
        }
        try:
            resp = await self._client.post(
                f"{GUPSHUP_API}/msg",
                data=payload,
                headers={"Idempotency-Key": idempotency_key},
            )
        except httpx.HTTPError as e:
            raise ProviderError(f"network error: {e}", retryable=True) from e

        if resp.status_code == 200:
            data = resp.json()
            if data.get("status") == "submitted":
                return ProviderResult(
                    provider_message_id=data.get("messageId", "")
                )
            # Gupshup returns 200 with error in body
            err_msg = data.get("message", resp.text)
            if "opted out" in err_msg.lower():
                raise OptOutError(err_msg)
            raise ProviderError(err_msg, retryable=False)

        body = resp.text
        log.warning("Gupshup %s: %s", resp.status_code, body[:500])
        if 500 <= resp.status_code < 600 or resp.status_code == 429:
            raise ProviderError(body, retryable=True)
        raise ProviderError(body, retryable=False)

    # --- send methods (WhatsAppProvider protocol) ---

    async def send_session(
        self, *, to_phone: str, from_phone: str, body: str, idempotency_key: str
    ) -> ProviderResult:
        """Send free-form text in 24h session window."""
        message = {"type": "text", "text": body}
        return await self._post_msg("whatsapp", to_phone, message, idempotency_key)

    async def send_image(
        self,
        *,
        to_phone: str,
        from_phone: str,
        image_url: str,
        caption: str = "",
        idempotency_key: str,
    ) -> ProviderResult:
        """Send image via Gupshup."""
        message = {
            "type": "image",
            "originalUrl": image_url,
            "previewUrl": image_url,
            "caption": caption,
        }
        return await self._post_msg("whatsapp", to_phone, message, idempotency_key)

    async def send_template(
        self,
        *,
        to_phone: str,
        from_phone: str,
        template_name: str,
        template_vars: dict,
        idempotency_key: str,
    ) -> ProviderResult:
        """Send pre-approved template via Gupshup."""
        lang = template_vars.pop("language", "en")
        params = []
        idx = 1
        while str(idx) in template_vars:
            params.append({"type": "text", "text": template_vars[str(idx)]})
            idx += 1
        message = {
            "type": "template",
            "template": {
                "name": template_name,
                "languageCode": lang,
                "body": params,
            },
        }
        return await self._post_msg("whatsapp", to_phone, message, idempotency_key)

    # --- webhook signature ---

    def verify_signature(self, headers: dict, body: bytes) -> bool:
        """Verify Gupshup webhook signature."""
        if not self._secret:
            return True
        sig = headers.get("gupshup-signature", "") or headers.get(
            "Gupshup-Signature", ""
        )
        if not sig:
            return False
        expected = hmac.new(self._secret, body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(sig, expected)

    # --- webhook parse ---

    def parse_webhook(self, body: bytes) -> list[InboundEvent]:
        """Parse Gupshup webhook payload into InboundEvents."""
        try:
            data = json.loads(body.decode())
        except json.JSONDecodeError:
            return []

        events: list[InboundEvent] = []
        event_type = data.get("type", "")

        if event_type == "message":
            payload = data.get("payload", {})
            msg_type = payload.get("type", "text")
            text = None
            media_url = None
            if msg_type == "text":
                text = payload.get("payload", {}).get("text", payload.get("text"))
            elif msg_type in ("image", "video", "audio", "document", "file"):
                media_url = payload.get("payload", {}).get("url")
                text = payload.get("payload", {}).get("caption")

            ts = data.get("timestamp")
            occurred = (
                datetime.fromtimestamp(int(ts) / 1000, tz=UTC) if ts else None
            )

            events.append(
                InboundEvent(
                    kind="message",
                    provider_message_id=payload.get("id", data.get("id", "")),
                    from_phone=payload.get("source", ""),
                    to_phone=payload.get("destination", ""),
                    text=text,
                    media_url=media_url,
                    occurred_at=occurred,
                    raw=data,
                )
            )

        elif event_type in ("message-event", "status"):
            payload = data.get("payload", {})
            status_map = {
                "enqueued": "sent",
                "sent": "sent",
                "delivered": "delivered",
                "read": "read",
                "failed": "failed",
            }
            gs_status = payload.get("type", payload.get("gsStatus", ""))
            status_val = status_map.get(gs_status)
            failure = None
            if status_val == "failed":
                failure = payload.get("payload", {}).get(
                    "reason", payload.get("reason", "unknown")
                )
            events.append(
                InboundEvent(
                    kind="status",
                    provider_message_id=payload.get("id", data.get("id", "")),
                    from_phone=payload.get("destination", ""),
                    to_phone=payload.get("source", ""),
                    status=status_val,
                    failure_reason=failure,
                    raw=data,
                )
            )

        return events
