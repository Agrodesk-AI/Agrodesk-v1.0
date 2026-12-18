"""WhatsApp Cloud API (Meta Graph API) provider.

Sends go to POST /{phone_number_id}/messages. Our code addresses senders by phone
number, so `phone_number_ids` maps each business number to Meta's id for it.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import re
from datetime import UTC, datetime

import httpx

from packages.channels.whatsapp.base import (
    InboundEvent,
    OptOutError,
    ProviderError,
    ProviderResult,
)

log = logging.getLogger("whatsapp.cloud_api")

# Languages our templates are submitted in; anything else falls back to English.
TEMPLATE_LANGUAGES = {"en", "hi", "mr"}

# Meta error codes worth retrying: throttling, temporary outages, and an expired
# token (190), so queued messages survive until the token is replaced.
RETRYABLE_CODES = {1, 2, 4, 190, 80007, 130429, 131000, 131016, 131056, 133004}
# The recipient blocked marketing messages from this business.
OPT_OUT_CODES = {131050}

STATUSES = {"sent", "delivered", "read", "failed"}
MEDIA_TYPES = {"image", "video", "audio", "document", "sticker"}


def _digits(phone: object) -> str:
    """Keep digits only: '+91 98765-43210' -> '919876543210'."""
    return re.sub(r"\D", "", str(phone or ""))


def _param_text(value: object) -> str:
    """Template variables can't be empty or contain newlines, tabs or long space runs."""
    return " ".join(str(value if value is not None else "").split()) or "-"


def _body_parameters(variables: dict) -> list[dict]:
    """Numbered variables go in {{1}}, {{2}} order; named ones carry their name."""
    if all(str(k).isdigit() for k in variables):
        ordered = sorted(variables.items(), key=lambda kv: int(kv[0]))
        return [{"type": "text", "text": _param_text(v)} for _, v in ordered]
    return [
        {"type": "text", "parameter_name": k, "text": _param_text(v)}
        for k, v in variables.items()
    ]


def _message_text(msg: dict) -> str | None:
    """Text the customer typed, tapped (button / list) or put as a media caption."""
    kind = msg.get("type")
    if kind == "text":
        return msg["text"]["body"]
    if kind == "button":  # quick reply on a template
        return msg["button"].get("text")
    if kind == "interactive":
        reply = msg["interactive"]
        chosen = reply.get("button_reply") or reply.get("list_reply") or {}
        return chosen.get("title")
    if kind in MEDIA_TYPES:
        return msg[kind].get("caption")
    return None


class CloudApiProvider:
    name = "cloud_api"

    def __init__(
        self,
        *,
        access_token: str,
        app_secret: str,
        phone_number_ids: dict[str, str],
        api_version: str,
        default_phone_number_id: str = "",
        transport: httpx.AsyncBaseTransport | None = None,  # tests pass a mock
    ) -> None:
        self._token = access_token
        self._secret = app_secret.encode()
        self._ids = {_digits(phone): pid for phone, pid in phone_number_ids.items()}
        self._base_url = f"https://graph.facebook.com/{api_version}"
        self._default_id = default_phone_number_id
        self._transport = transport

    # --- send ---

    async def send_session(
        self, *, to_phone: str, from_phone: str, body: str, idempotency_key: str
    ) -> ProviderResult:
        """Free-form text; only allowed within 24 h of the customer's last message."""
        content = {"type": "text", "text": {"body": body, "preview_url": True}}
        return await self._send(to_phone, from_phone, content, idempotency_key)

    async def send_image(
        self,
        *,
        to_phone: str,
        from_phone: str,
        image_url: str,
        caption: str = "",
        idempotency_key: str,
    ) -> ProviderResult:
        image = {"link": image_url}
        if caption:
            image["caption"] = caption
        content = {"type": "image", "image": image}
        return await self._send(to_phone, from_phone, content, idempotency_key)

    async def send_template(
        self,
        *,
        to_phone: str,
        from_phone: str,
        template_name: str,
        template_vars: dict,
        idempotency_key: str,
    ) -> ProviderResult:
        """Pre-approved template. `language` in template_vars picks the translation."""
        variables = dict(template_vars)
        language = variables.pop("language", None)
        template: dict = {
            "name": template_name,
            "language": {"code": language if language in TEMPLATE_LANGUAGES else "en"},
        }
        if variables:
            template["components"] = [
                {"type": "body", "parameters": _body_parameters(variables)}
            ]
        content = {"type": "template", "template": template}
        return await self._send(to_phone, from_phone, content, idempotency_key)

    async def _send(
        self, to_phone: str, from_phone: str, content: dict, idempotency_key: str
    ) -> ProviderResult:
        phone_number_id = self._ids.get(_digits(from_phone), self._default_id)
        if not phone_number_id:
            raise ProviderError("no_phone_number_id", retryable=False)
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": _digits(to_phone),
            # Echoed back in status webhooks for tracing. Meta does NOT dedupe on it.
            "biz_opaque_callback_data": idempotency_key,
            **content,
        }
        try:
            # New client per send: each Celery task runs its own event loop.
            async with httpx.AsyncClient(
                transport=self._transport, timeout=15
            ) as client:
                res = await client.post(
                    f"{self._base_url}/{phone_number_id}/messages",
                    json=payload,
                    headers={"Authorization": f"Bearer {self._token}"},
                )
        except httpx.HTTPError as e:
            raise ProviderError(f"network:{type(e).__name__}") from e

        try:
            data = res.json()
        except ValueError:
            data = {}
        if not isinstance(data, dict):
            data = {}
        if res.is_success:
            try:
                return ProviderResult(provider_message_id=data["messages"][0]["id"])
            except (KeyError, IndexError, TypeError) as e:
                # Accepted but unreadable: retrying would message the customer twice.
                raise ProviderError("meta:no_message_id", retryable=False) from e
        self._raise_for_error(res.status_code, data)

    @staticmethod
    def _raise_for_error(status_code: int, data: dict) -> None:
        """Turn a Meta error response into the outbox's retry / reject exceptions."""
        error = data.get("error") or {}
        code = error.get("code")
        message = f"meta:{status_code}:{code}"
        if code in OPT_OUT_CODES:
            raise OptOutError(message)
        retryable = (
            status_code >= 500 or status_code in (401, 429) or code in RETRYABLE_CODES
        )
        raise ProviderError(message, retryable=retryable)

    # --- webhook ---

    def sign(self, body: bytes) -> str:
        return "sha256=" + hmac.new(self._secret, body, hashlib.sha256).hexdigest()

    def verify_signature(self, headers: dict, body: bytes) -> bool:
        """Meta signs the raw body with the app secret."""
        sig = headers.get("x-hub-signature-256") or ""
        return hmac.compare_digest(sig.encode(), self.sign(body).encode())

    def parse_webhook(self, body: bytes) -> list[InboundEvent]:
        """Flatten entry[].changes[].value into events. A bad item is skipped, not
        raised, so it can't make Meta redeliver the whole batch."""
        try:
            data = json.loads(body)
        except ValueError:
            return []
        if not isinstance(data, dict):
            return []
        events: list[InboundEvent] = []
        for entry in data.get("entry", []):
            for change in entry.get("changes", []):
                if change.get("field") != "messages":
                    continue
                value = change.get("value", {})
                business = "+" + _digits(
                    value.get("metadata", {}).get("display_phone_number")
                )
                for parse, items in (
                    (self._parse_message, value.get("messages", [])),
                    (self._parse_status, value.get("statuses", [])),
                ):
                    for raw in items:
                        try:
                            event = parse(raw, business)
                        except (KeyError, TypeError, ValueError, AttributeError):
                            log.warning("skipped malformed webhook item", exc_info=True)
                            continue
                        if event is not None:
                            events.append(event)
        return events

    @staticmethod
    def _parse_message(raw: dict, business: str) -> InboundEvent | None:
        kind = raw.get("type")
        text = _message_text(raw)
        # Media arrives as an id; downloading it needs a separate authenticated call.
        media = f"wa-media:{raw[kind]['id']}" if kind in MEDIA_TYPES else None
        sender = _digits(raw.get("from"))
        if not sender or (text is None and media is None):
            # Reactions, locations, system notices, or a sender whose number is hidden.
            log.info("ignored whatsapp message of type %s", kind)
            return None
        return InboundEvent(
            kind="message",
            provider_message_id=raw["id"],
            from_phone="+" + sender,
            to_phone=business,
            text=text,
            media_url=media,
            media_kind=kind if media else None,
            occurred_at=datetime.fromtimestamp(int(raw["timestamp"]), UTC),
            raw=raw,
        )

    @staticmethod
    def _parse_status(raw: dict, business: str) -> InboundEvent | None:
        if raw.get("status") not in STATUSES:
            return None
        errors = raw.get("errors") or []
        reason = (
            f"{errors[0].get('code')}: {errors[0].get('title')}" if errors else None
        )
        return InboundEvent(
            kind="status",
            provider_message_id=raw["id"],
            from_phone="",
            to_phone=business,
            status=raw["status"],
            failure_reason=reason,
            raw=raw,
        )
