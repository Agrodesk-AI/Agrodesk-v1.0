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
    # Knowledge base
    embedding_provider: str = "fake"  # fake | openai | voyage | cohere | …
    embedding_dims: int = 384
    kb_chunk_size: int = 800
    kb_chunk_overlap: int = 100
    kb_max_upload_bytes: int = 4 * 1024 * 1024
    # Lead routing (design §3.3)
    lead_routing_sla_hours: float = 4.0  # business hours before re-route
    lead_routing_max_reroutes: int = 3
    lead_routing_candidates: int = 4  # ranked list kept per interest
    farmer_interest_daily_limit: int = 3
    # LLM (DECISIONS 2026-12-10: Claude). Credentials: ANTHROPIC_API_KEY in the env.
    llm_provider: str = "fake"  # fake | claude
    llm_model_default: str = "claude-opus-5-5"  # routine replies
    llm_model_strong: str = "claude-opus-5-5"  # complex turns / low-confidence KB hits
    llm_effort: str = "medium"  # low | medium | high | xhigh | max
    llm_timeout_sec: float = 10.0  # design §4.3: give up after 10 s
    llm_max_retries: int = 2
    llm_use_fallbacks: bool = True  # server-side refusal fallback
    # Mitra agent (E8)
    mitra_enabled: bool = True  # global kill switch; dealers also opt in (agent_enabled)
    mitra_human_followup_minutes: int = 5  # human task on a new WhatsApp lead (design §2.2)
    mitra_run_batch: int = 20  # runs claimed per worker tick
    mitra_max_attempts: int = 3
    mitra_min_confidence: float = 0.6  # below this (intent or draft) -> hand off
    mitra_kb_low_score: float = 0.35  # top KB hit below this -> strong model tier
    # M3 silent-lead sequence: at most 3 automated messages in 5 days, then a human task.
    mitra_sequence_enabled: bool = True
    mitra_sequence_window_days: int = 5
    mitra_followup_1_after_hours: int = 24  # since the last message either way
    mitra_followup_2_after_hours: int = 48
    mitra_handoff_after_hours: int = 48  # after the last nudge
    mitra_first_reply_max_age_hours: int = 24  # older new leads get no first template
    # WhatsApp template names (must be approved in the dealer's WABA).
    mitra_template_first_reply: str = "mitra_first_reply"
    mitra_template_followup_1: str = "mitra_followup_1"
    mitra_template_followup_2: str = "mitra_followup_2"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
