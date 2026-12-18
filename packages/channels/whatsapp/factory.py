from __future__ import annotations

from app.core.config import settings

from packages.channels.whatsapp.base import WhatsAppProvider
from packages.channels.whatsapp.cloud_api import CloudApiProvider
from packages.channels.whatsapp.fake import FakeWhatsAppProvider

_provider: WhatsAppProvider | None = None


def _cloud_api() -> CloudApiProvider:
    """Build the real provider; refuse to start half-configured or with the dev secret,
    which is public in the repo and would let anyone forge webhooks."""
    secret = settings.whatsapp_webhook_secret
    if not settings.whatsapp_access_token:
        raise RuntimeError("WHATSAPP_ACCESS_TOKEN is required for cloud_api")
    if not secret or secret == "dev-whatsapp-secret":
        raise RuntimeError(
            "WHATSAPP_WEBHOOK_SECRET must be the Meta app secret for cloud_api"
        )
    return CloudApiProvider(
        access_token=settings.whatsapp_access_token,
        app_secret=secret,
        phone_number_ids=settings.whatsapp_phone_number_ids,
        api_version=settings.whatsapp_api_version,
        default_phone_number_id=settings.whatsapp_phone_number_id,
    )


def get_provider() -> WhatsAppProvider:
    """Return the platform-default WhatsApp provider singleton."""
    global _provider
    if _provider is None:
        name = (settings.whatsapp_provider or "fake").lower()
        if name == "fake":
            _provider = FakeWhatsAppProvider(secret=settings.whatsapp_webhook_secret)
        elif name == "cloud_api":
            _provider = _cloud_api()
        elif name == "gupshup":
            from packages.channels.whatsapp.gupshup import GupshupProvider

            _provider = GupshupProvider(
                app_name=settings.gupshup_app_name,
                api_key=settings.gupshup_api_key,
                source_phone=settings.gupshup_source_phone,
                webhook_secret=settings.gupshup_webhook_secret,
            )
        else:
            raise RuntimeError(f"unknown whatsapp_provider: {name}")
    return _provider


def get_dealer_provider(
    *,
    gupshup_app_id: str | None,
    gupshup_api_key: str | None,
    waba_phone_number_id: str | None,
) -> WhatsAppProvider:
    """Resolve per-dealer provider: BYOWABA credentials or platform default."""
    if gupshup_app_id and gupshup_api_key and waba_phone_number_id:
        from packages.channels.whatsapp.gupshup import GupshupProvider

        return GupshupProvider(
            app_name=gupshup_app_id,
            api_key=gupshup_api_key,
            source_phone=waba_phone_number_id,
        )
    return get_provider()


def reset_provider() -> None:
    """Test helper; forces re-initialization."""
    global _provider
    _provider = None
