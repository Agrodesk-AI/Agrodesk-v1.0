from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    env: str = "local"
    database_url: str = "postgresql+asyncpg://agrodesk:agrodesk@localhost:5432/agrodesk"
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
    # Knowledge base
    embedding_provider: str = "fake"  # fake | openai | voyage | cohere | …
    embedding_dims: int = 384
    kb_chunk_size: int = 800
    kb_chunk_overlap: int = 100
    kb_max_upload_bytes: int = 4 * 1024 * 1024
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
