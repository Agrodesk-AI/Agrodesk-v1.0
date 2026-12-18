"""Meta Cloud API adapter. HTTP is mocked; nothing here reaches Meta or the database."""

import json

import httpx
import pytest
from httpx import ASGITransport, AsyncClient
from packages.channels.whatsapp import OptOutError, ProviderError
from packages.channels.whatsapp.cloud_api import CloudApiProvider
from packages.channels.whatsapp.factory import get_provider, reset_provider

from app.core.config import settings
from app.main import app
from app.services.outbox_service import _send_vars

BUSINESS = "+919100000001"


def _provider(handler=None) -> CloudApiProvider:
    return CloudApiProvider(
        access_token="tok",
        app_secret="app-secret",
        phone_number_ids={BUSINESS: "PNID"},
        api_version="v24.0",
        transport=httpx.MockTransport(handler) if handler else None,
    )


def _recorder(requests: list):
    """Mock Meta endpoint that accepts every message and records the request."""

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"messages": [{"id": "wamid.1"}]})

    return handler


async def _send(provider: CloudApiProvider, from_phone: str = BUSINESS):
    return await provider.send_session(
        to_phone="+919876543210", from_phone=from_phone, body="Hi", idempotency_key="k1"
    )


async def _send_template(variables: dict) -> dict:
    requests: list[httpx.Request] = []
    await _provider(_recorder(requests)).send_template(
        to_phone="+919876543210",
        from_phone=BUSINESS,
        template_name="t",
        template_vars=variables,
        idempotency_key="k",
    )
    return json.loads(requests[0].content)["template"]


async def test_session_request_shape():
    requests: list[httpx.Request] = []
    res = await _send(_provider(_recorder(requests)))
    assert res.provider_message_id == "wamid.1"
    assert str(requests[0].url) == "https://graph.facebook.com/v24.0/PNID/messages"
    assert requests[0].headers["authorization"] == "Bearer tok"
    body = json.loads(requests[0].content)
    assert body["to"] == "919876543210"
    assert body["text"]["body"] == "Hi"


async def test_numbered_variables_are_in_numeric_order():
    variables = {str(n): f"v{n}" for n in (10, 2, 1, 3, 4, 5, 6, 7, 8, 9)}
    t = await _send_template({**variables, "language": "mr"})
    assert t["language"] == {"code": "mr"}
    texts = [p["text"] for p in t["components"][0]["parameters"]]
    assert texts == [f"v{n}" for n in range(1, 11)]


async def test_named_variables_cleaned_and_unknown_language_falls_back():
    t = await _send_template({"name": "Ram\nPatil", "price": "", "language": "ta"})
    assert t["language"] == {"code": "en"}
    assert t["components"][0]["parameters"] == [
        {"type": "text", "parameter_name": "name", "text": "Ram Patil"},
        {"type": "text", "parameter_name": "price", "text": "-"},
    ]


@pytest.mark.parametrize(
    ("status", "code", "retryable"),
    [(500, 131000, True), (429, 130429, True), (401, 190, True), (400, 132001, False)],
)
async def test_error_mapping(status, code, retryable):
    def handler(_):
        return httpx.Response(status, json={"error": {"code": code, "message": "x"}})

    with pytest.raises(ProviderError) as e:
        await _send(_provider(handler))
    assert e.value.retryable is retryable


async def test_marketing_opt_out_maps_to_opt_out_error():
    def handler(_):
        return httpx.Response(400, json={"error": {"code": 131050, "message": "x"}})

    with pytest.raises(OptOutError):
        await _send(_provider(handler))


async def test_network_failure_is_retryable_and_unmapped_number_is_not():
    def handler(request):
        raise httpx.ConnectError("down", request=request)

    with pytest.raises(ProviderError) as e:
        await _send(_provider(handler))
    assert e.value.retryable is True
    with pytest.raises(ProviderError) as e:
        await _send(_provider(), from_phone="+919999999999")
    assert e.value.retryable is False


def _webhook(messages=(), statuses=()) -> bytes:
    value = {
        "metadata": {"display_phone_number": "91 91000 00001", "phone_number_id": "PNID"},
        "messages": list(messages),
        "statuses": list(statuses),
    }
    return json.dumps({"entry": [{"changes": [{"field": "messages", "value": value}]}]}).encode()


def test_parse_messages_and_skip_unusable_ones():
    base = {"from": "919876543210", "timestamp": "1765600000"}
    events = _provider().parse_webhook(
        _webhook(
            [
                {**base, "id": "m1", "type": "text", "text": {"body": "Namaste"}},
                {**base, "id": "m2", "type": "button", "button": {"text": "Yes"}},
                {**base, "id": "m3", "type": "image", "image": {"id": "MEDIA"}},
                {**base, "id": "m7", "type": "audio", "audio": {"id": "VOICE"}},
                {**base, "id": "m8", "type": "image", "image": {"id": "CAP", "caption": "Price?"}},
                {**base, "id": "m4", "type": "reaction", "reaction": {"emoji": "x"}},
                {"id": "m5", "timestamp": "1", "type": "text", "text": {"body": "no sender"}},
                {**base, "id": "m6", "type": "text"},  # malformed
            ]
        )
    )
    assert [(e.provider_message_id, e.text, e.media_url, e.media_kind) for e in events] == [
        ("m1", "Namaste", None, None),
        ("m2", "Yes", None, None),
        ("m3", None, "wa-media:MEDIA", "image"),
        ("m7", None, "wa-media:VOICE", "audio"),
        ("m8", "Price?", "wa-media:CAP", "image"),
    ]
    assert events[0].from_phone == "+919876543210"
    assert events[0].to_phone == BUSINESS
    assert events[0].occurred_at.timestamp() == 1765600000


def test_parse_statuses():
    failed = {
        "id": "w1",
        "status": "failed",
        "errors": [{"code": 131026, "title": "Undeliverable"}],
    }
    events = _provider().parse_webhook(
        _webhook(statuses=[failed, {"id": "w2", "status": "deleted"}])
    )
    assert len(events) == 1
    assert events[0].status == "failed"
    assert events[0].failure_reason == "131026: Undeliverable"


def test_signature():
    p = _provider()
    assert p.verify_signature({"x-hub-signature-256": p.sign(b"body")}, b"body")
    assert not p.verify_signature({"x-hub-signature-256": p.sign(b"body")}, b"tampered")
    assert not p.verify_signature({}, b"body")


def test_outbox_passes_language_from_either_place():
    assert _send_vars({"template_vars": {"1": "a"}, "language": "mr"}) == {
        "1": "a",
        "language": "mr",
    }
    assert _send_vars({"template_vars": {"1": "a", "language": "hi"}})["language"] == "hi"


def test_factory_rejects_dev_secret(monkeypatch):
    monkeypatch.setattr(settings, "whatsapp_provider", "cloud_api")
    monkeypatch.setattr(settings, "whatsapp_access_token", "tok")
    monkeypatch.setattr(settings, "whatsapp_webhook_secret", "dev-whatsapp-secret")
    reset_provider()
    with pytest.raises(RuntimeError, match="WHATSAPP_WEBHOOK_SECRET"):
        get_provider()
    monkeypatch.setattr(settings, "whatsapp_webhook_secret", "real")
    assert get_provider().name == "cloud_api"
    reset_provider()


@pytest.mark.parametrize(
    ("configured", "sent", "expected"),
    [("tok", "tok", 200), ("tok", "wrong", 403), ("", "", 403)],
)
async def test_webhook_verification(monkeypatch, configured, sent, expected):
    monkeypatch.setattr(settings, "whatsapp_verify_token", configured)
    params = {"hub.mode": "subscribe", "hub.verify_token": sent, "hub.challenge": "12345"}
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        r = await c.get("/v1/webhooks/whatsapp", params=params)
    assert r.status_code == expected
    if expected == 200:
        assert r.text == "12345"


@pytest.mark.asyncio
@pytest.mark.parametrize("signing_secret", ["", "unit-test-signing-secret"])
async def test_gupshup_rejects_unsigned_events(signing_secret, monkeypatch):
    monkeypatch.setattr(settings, "gupshup_webhook_secret", signing_secret)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post("/v1/webhooks/gupshup", json={})
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_cloud_api_sends_images_with_legacy_sender_id():
    requests: list[httpx.Request] = []
    provider = CloudApiProvider(
        access_token="tok",
        app_secret="app-secret",
        phone_number_ids={},
        api_version="v24.0",
        default_phone_number_id="LEGACY",
        transport=httpx.MockTransport(_recorder(requests)),
    )
    await provider.send_image(
        to_phone="+919876543210",
        from_phone=BUSINESS,
        image_url="https://example.test/photo.jpg",
        caption="Tractor photo",
        idempotency_key="image-key",
    )
    [request] = requests
    assert request.url.path == "/v24.0/LEGACY/messages"
    body = json.loads(request.content)
    assert body["image"] == {"link": "https://example.test/photo.jpg", "caption": "Tractor photo"}
    assert body["biz_opaque_callback_data"] == "image-key"
