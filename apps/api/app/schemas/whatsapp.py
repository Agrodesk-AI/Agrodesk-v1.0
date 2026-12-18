from pydantic import BaseModel


class WhatsAppConfigOut(BaseModel):
    """Current dealer WhatsApp configuration."""

    wa_provider: str
    gupshup_app_id: str | None = None
    waba_id: str | None = None
    waba_phone_number_id: str | None = None
    whatsapp_number: str | None = None


class ByowabaCredentialsIn(BaseModel):
    """Credentials returned by Gupshup embedded signup callback."""

    gupshup_app_id: str
    gupshup_api_key: str
    waba_id: str
    waba_phone_number_id: str


class TestMessageIn(BaseModel):
    """Send test message to verify WA setup."""

    to_phone: str
    message: str = "Hello from Agrodesk! Your WhatsApp is connected."
