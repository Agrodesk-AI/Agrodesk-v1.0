"""WhatsApp Cloud API provider — sends via graph.facebook.com."""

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

log = logging.getLogger("whatsapp.cloud_api")

GRAPH_URL = "https://graph.facebook.com/v23.0"


class CloudApiProvider:
    """WhatsApp Cloud API (Meta direct) implementation."""

    name = "cloud_api"

    def __init__(
        self,
        *,
        phone_number_id: str,
        access_token: str,
        webhook_secret: str,
    ) -> None:
        self._phone_number_id = phone_number_id
        self._token = access_token
        self._secret = webhook_secret.encode()
        self._client = httpx.AsyncClient(
            base_url=f"{GRAPH_URL}/{phone_number_id}",
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=30.0,
        )

    # --- send helpers ---

    async def _post(self, payload: dict, idempotency_key: str) -> ProviderResult:
        """POST to /messages and return provider message id."""
        try:
            resp = await self._client.post(
                "/messages",
                json=payload,
                headers={"Idempotency-Key": idempotency_key},
            )
        except httpx.HTTPError as e:
            raise ProviderError(f"network error: {e}", retryable=True) from e

        if resp.status_code == 200:
            data = resp.json()
            wamid = data["messages"][0]["id"]
            return ProviderResult(provider_message_id=wamid)

        body = resp.text
        log.warning("Cloud API %s: %s", resp.status_code, body[:500])

        # 400-level with specific error codes
        if resp.status_code == 400:
            try:
                err = resp.json()
                code = err.get("error", {}).get("code", 0)
                # 131049 = user opted out / blocked
                if code == 131049:
                    raise OptOutError(body)
            except (json.JSONDecodeError, KeyError):
                pass
            raise ProviderError(body, retryable=False)

        if 500 <= resp.status_code < 600 or resp.status_code == 429:
            raise ProviderError(body, retryable=True)

        raise ProviderError(body, retryable=False)

    # --- send methods ---

    async def send_session(
        self, *, to_phone: str, from_phone: str, body: str, idempotency_key: str
    ) -> ProviderResult:
        """Send a free-form text inside the 24h session window."""
        payload = {
            "messaging_product": "whatsapp",
            "to": to_phone,
            "type": "text",
            "text": {"body": body},
        }
        return await self._post(payload, idempotency_key)

    async def send_image(
        self,
        *,
        to_phone: str,
        from_phone: str,
        image_url: str,
        caption: str = "",
        idempotency_key: str,
    ) -> ProviderResult:
        """Send an image message via Cloud API."""
        image_obj: dict[str, str] = {"link": image_url}
        if caption:
            image_obj["caption"] = caption
        payload = {
            "messaging_product": "whatsapp",
            "to": to_phone,
            "type": "image",
            "image": image_obj,
        }
        return await self._post(payload, idempotency_key)

    async def send_template(
        self,
        *,
        to_phone: str,
        from_phone: str,
        template_name: str,
        template_vars: dict,
        idempotency_key: str,
    ) -> ProviderResult:
        """Send a pre-approved template message."""
        lang = template_vars.pop("language", "en")
        # Build positional body parameters from numbered keys
        params = []
        idx = 1
        while str(idx) in template_vars:
            params.append({"type": "text", "text": template_vars[str(idx)]})
            idx += 1
        components = []
        if params:
            components.append({"type": "body", "parameters": params})
        payload = {
            "messaging_product": "whatsapp",
            "to": to_phone,
            "type": "template",
            "template": {
                "name": template_name,
                "language": {"code": lang},
                "components": components,
            },
        }
        return await self._post(payload, idempotency_key)

    # --- webhook signature ---

    def verify_signature(self, headers: dict, body: bytes) -> bool:
        """Verify X-Hub-Signature-256 from Meta webhook."""
        sig = headers.get("x-hub-signature-256", "")
        if not sig.startswith("sha256="):
            return False
        expected = "sha256=" + hmac.new(self._secret, body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(sig, expected)

    # --- webhook parse ---

    def parse_webhook(self, body: bytes) -> list[InboundEvent]:
        """Parse Cloud API webhook payload into InboundEvents."""
        try:
            data = json.loads(body.decode())
        except json.JSONDecodeError:
            return []

        events: list[InboundEvent] = []
        for entry in data.get("entry", []):
            for change in entry.get("changes", []):
                value = change.get("value", {})
                metadata = value.get("metadata", {})
                to_phone = metadata.get("display_phone_number", "")

                # Inbound messages
                for msg in value.get("messages", []):
                    text = None
                    media_url = None
                    msg_type = msg.get("type", "text")
                    if msg_type == "text":
                        text = msg.get("text", {}).get("body")
                    elif msg_type in ("image", "video", "audio", "document"):
                        media_obj = msg.get(msg_type, {})
                        media_url = media_obj.get("id")
                        text = media_obj.get("caption")

                    ts = msg.get("timestamp")
                    occurred = datetime.fromtimestamp(int(ts), tz=UTC) if ts else None

                    events.append(
                        InboundEvent(
                            kind="message",
                            provider_message_id=msg["id"],
                            from_phone=msg["from"],
                            to_phone=to_phone,
                            text=text,
                            media_url=media_url,
                            occurred_at=occurred,
                            raw=msg,
                        )
                    )

                # Status updates
                for st in value.get("statuses", []):
                    status_map = {
                        "sent": "sent",
                        "delivered": "delivered",
                        "read": "read",
                        "failed": "failed",
                    }
                    status_val = status_map.get(st.get("status"))
                    failure = None
                    if status_val == "failed":
                        errs = st.get("errors", [])
                        failure = errs[0].get("title") if errs else "unknown"

                    events.append(
                        InboundEvent(
                            kind="status",
                            provider_message_id=st["id"],
                            from_phone=st.get("recipient_id", ""),
                            to_phone=to_phone,
                            status=status_val,
                            failure_reason=failure,
                            raw=st,
                        )
                    )
        return events
