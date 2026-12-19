"""S3 staging keeps raw image uploads private until the API validates them."""

import io
from urllib.parse import parse_qs, urlsplit

import boto3
import pytest
from PIL import Image

from app.core import media
from app.core.config import settings
from app.services import outbox_service
from tests.test_outbox import _make_session_conversation, _mklead_and_customer
from tests.test_stock import _jpeg, _stock, _world


@pytest.fixture
def bucket(monkeypatch):
    moto = pytest.importorskip("moto")
    with moto.mock_aws():
        monkeypatch.setattr(settings, "media_storage", "s3")
        monkeypatch.setattr(settings, "s3_bucket", "agrodesk-media-test")
        monkeypatch.setattr(settings, "s3_region", "us-east-1")
        monkeypatch.setattr(settings, "s3_endpoint_url", "")
        monkeypatch.setattr(settings, "s3_prefix", "photos/")
        media.get_storage.cache_clear()
        s3 = boto3.client("s3", region_name="us-east-1")
        s3.create_bucket(Bucket=settings.s3_bucket)
        yield s3
        media.get_storage.cache_clear()


@pytest.mark.asyncio
async def test_stock_direct_upload_is_scoped_and_reencoded(client, bucket):
    dealer = await _world(client)
    other = await _world(client, 2)
    stock = await _stock(client, dealer["h"])
    other_stock = await _stock(client, other["h"])
    path = f"/v1/stock/{stock['id']}/photos"
    other_path = f"/v1/stock/{other_stock['id']}/photos"
    raw = _jpeg(w=1800, h=1200)

    denied = await client.post(path + "/upload", headers=other["h"], json={"size": len(raw)})
    assert denied.status_code == 404
    proposal = await client.post(path + "/upload", headers=dealer["h"], json={"size": len(raw)})
    assert proposal.status_code == 200, proposal.text
    directions = proposal.json()
    ticket = directions["ticket"]
    params = parse_qs(urlsplit(directions["url"]).query)
    assert params["X-Amz-Expires"] == ["300"]
    assert {"content-length", "content-type", "if-none-match"} <= set(
        params["X-Amz-SignedHeaders"][0].split(";")
    )

    denied = await client.post(other_path, headers=other["h"], data={"ticket": ticket})
    assert denied.status_code == 404
    missing = await client.post(path, headers=dealer["h"], data={"ticket": ticket})
    assert missing.status_code == 409

    nonce = ticket.split(".", 1)[0]
    key = f"photos/{dealer['dealer']}/{nonce}"
    assert urlsplit(directions["url"]).path.endswith(f"/{key}.tmp")
    bucket.put_object(Bucket=settings.s3_bucket, Key=key + ".tmp", Body=raw)
    for _ in range(2):
        result = await client.post(path, headers=dealer["h"], data={"ticket": ticket})
        assert result.status_code == 201, result.text
        [photo] = result.json()["photos"]
        assert urlsplit(photo["url"]).path.endswith(f"/{key}.jpg")
        assert "X-Amz-Expires" in parse_qs(urlsplit(photo["url"]).query)
    stored = bucket.get_object(Bucket=settings.s3_bucket, Key=key + ".jpg")["Body"].read()
    with Image.open(io.BytesIO(stored)) as cleaned:
        assert cleaned.width == settings.media_max_side
        assert not cleaned.getexif()


@pytest.mark.asyncio
async def test_inbox_direct_upload_stays_in_the_customer_tenant(client, bucket):
    dealer = await _world(client)
    other = await _world(client, 2)
    lead = await _mklead_and_customer(client, dealer["h"], "9877000121")
    other_lead = await _mklead_and_customer(client, other["h"], "9877000122")
    await _make_session_conversation(dealer["dealer"], lead["customer_id"])
    raw = _jpeg(w=40, h=30)
    path = f"/v1/inbox/{lead['customer_id']}/reply-media"
    denied = await client.post(path + "/upload", headers=other["h"], json={"size": len(raw)})
    assert denied.status_code == 404
    proposal = await client.post(path + "/upload", headers=dealer["h"], json={"size": len(raw)})
    assert proposal.status_code == 200, proposal.text
    ticket = proposal.json()["ticket"]
    body = {"ticket": ticket, "client_key": "s3-photo-1"}
    denied = await client.post(
        f"/v1/inbox/{other_lead['customer_id']}/reply-media", headers=other["h"], data=body
    )
    assert denied.status_code == 404
    nonce = ticket.split(".", 1)[0]
    key = f"photos/{dealer['dealer']}/{nonce}.tmp"
    bucket.put_object(Bucket=settings.s3_bucket, Key=key, Body=raw)
    result = await client.post(path, headers=dealer["h"], data=body)
    assert result.status_code == 201, result.text
    again = await client.post(path, headers=dealer["h"], data=body)
    assert again.json()["outbox_id"] == result.json()["outbox_id"]
    dispatched = await outbox_service.process_pending()
    assert dispatched["sent"] == 1
    thread = await client.get(f"/v1/inbox/{lead['customer_id']}", headers=dealer["h"])
    assert thread.status_code == 200, thread.text
    [image] = [item for item in thread.json()["items"] if item.get("media_url")]
    assert image["media_kind"] == "image"
    url = image["media_url"]
    assert "X-Amz-Expires" in parse_qs(urlsplit(url).query)
    assert urlsplit(url).path.endswith(".jpg")
