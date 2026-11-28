from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    env: str = "local"
    # Runtime role: must be NOSUPERUSER NOBYPASSRLS or tenant RLS is silently off.
    database_url: str = "postgresql+asyncpg://agrodesk_app:agrodesk_app@localhost:5433/agrodesk"
    # Owner role used only by alembic (DDL, extensions). Falls back to database_url.
    migrations_database_url: str | None = None
    # Escape hatch for the startup RLS guard; honoured only when env == "local".
    allow_rls_bypass_role: bool = False
    redis_url: str = "redis://localhost:6379/0"
    jwt_secret: str = "change-me"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60
    refresh_token_days: int = 30
    otp_length: int = 6
    otp_ttl_minutes: int = 5
    otp_max_per_hour: int = 3
    otp_max_attempts: int = 5
    default_phone_region: str = "IN"
    sms_provider: str = "fake"
    overdue_threshold_hours: int = 2
    stale_lead_days: int = 14
    whatsapp_provider: str = "fake"
    whatsapp_webhook_secret: str = "dev-whatsapp-secret"
    whatsapp_session_window_hours: int = 24
    outbox_max_attempts: int = 6
    # Agrodesk's own WA number: staff messages (owner brief) come from us, not the dealer.
    platform_whatsapp_number: str = ""
    # Knowledge base
    embedding_provider: str = "fake"  # fake | openai | voyage | cohere | …
    embedding_dims: int = 384
    kb_chunk_size: int = 800
    kb_chunk_overlap: int = 100
    kb_max_upload_bytes: int = 4 * 1024 * 1024
    # Media (used-stock photos)
    media_dir: str = "./var/media"
    media_max_upload_bytes: int = 8 * 1024 * 1024
    media_max_side: int = 1600
    media_url_ttl_seconds: int = 3600
    stock_max_photos: int = 8
    # Public listing links sent to customers (stock share). The web app serves /s/<token>.
    public_web_url: str = "http://localhost:3010"
    stock_share_ttl_days: int = 30
    # Hour-based next service: date estimate when only an hour-meter target is given.
    service_avg_hours_per_day: float = 4.0
    # Lead routing (design §3.3)
    lead_routing_sla_hours: float = 4.0  # business hours before re-route
    lead_routing_max_reroutes: int = 3
    lead_routing_candidates: int = 4  # ranked list kept per interest
    farmer_interest_daily_limit: int = 3
    # Mitra agent
    agent_enabled: bool = True  # global kill switch (per-dealer: dealers.agent_enabled)
    agent_enqueue: bool = True  # dispatch Celery task from the webhook (sweep is the safety net)
    llm_provider: str = "fake"  # fake | anthropic | …
    agent_model_cheap: str = "mitra-cheap"
    agent_model_strong: str = "mitra-strong"
    agent_min_confidence: float = 0.5
    agent_kb_low_confidence: float = 0.3  # top KB score below this routes to the strong model
    agent_history_turns: int = 8


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
