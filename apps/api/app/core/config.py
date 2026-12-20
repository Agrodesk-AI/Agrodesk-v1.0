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
    whatsapp_provider: str = "fake"  # fake | cloud_api
    whatsapp_webhook_secret: str = "dev-whatsapp-secret"  # cloud_api: the Meta app secret
    whatsapp_verify_token: str = ""  # we choose it; Meta echoes it when verifying the webhook
    whatsapp_access_token: str = ""
    whatsapp_api_version: str = "v24.0"
    # Business number -> Meta phone number id, e.g. {"+919100000001": "1234567890"}
    whatsapp_phone_number_ids: dict[str, str] = {}
    whatsapp_phone_number_id: str = ""  # Legacy default sender
    whatsapp_session_window_hours: int = 24
    # Gupshup BSP (default/platform credentials)
    gupshup_app_name: str = ""
    gupshup_api_key: str = ""
    gupshup_source_phone: str = ""
    gupshup_partner_token: str = ""  # Partner API token for BYOWABA onboarding
    gupshup_webhook_secret: str = ""
    outbox_max_attempts: int = 6
    # Agrodesk's own WA number: staff messages (owner brief) come from us, not the dealer.
    platform_whatsapp_number: str = ""
    # Knowledge base
    embedding_provider: str = "fake"  # fake | openai | cohere
    embedding_model: str = "text-embedding-3-small"  # model name for the provider
    embedding_dims: int = 384
    openai_api_key: str = ""  # for embedding_provider=openai
    cohere_api_key: str = ""  # for embedding_provider=cohere
    # LLM provider for Mitra agent
    anthropic_api_key: str = ""  # for llm_provider=anthropic
    # Mitra agent behaviour
    agent_enabled: bool = True  # global kill switch
    munshi_enabled: bool = True  # owner assistant kill switch
    agent_model_cheap: str = "claude-haiku-5-5"  # routine queries, high KB confidence
    agent_model_strong: str = "claude-sonnet-5-5"  # weak KB hits, harder reasoning
    agent_kb_low_confidence: float = 0.4  # below this → use strong model
    agent_min_confidence: float = 0.5  # below this → hand off to human
    agent_history_turns: int = 10  # conversation turns loaded for context
    kb_chunk_size: int = 800
    kb_chunk_overlap: int = 100
    kb_max_upload_bytes: int = 4 * 1024 * 1024
    # Media storage (used-stock photos + inbox images)
    media_storage: str = "local"  # local | s3
    media_dir: str = "./var/media"  # for media_storage=local
    # S3-compatible storage (AWS S3, Cloudflare R2, MinIO)
    s3_bucket: str = ""
    s3_region: str = "auto"
    s3_endpoint_url: str = ""  # R2: https://<account>.r2.cloudflarestorage.com
    s3_access_key_id: str = ""
    s3_secret_access_key: str = ""
    s3_prefix: str = "media/"  # key prefix inside the bucket
    media_max_upload_bytes: int = 8 * 1024 * 1024
    media_max_side: int = 1600
    media_url_ttl_seconds: int = 3600
    stock_max_photos: int = 8
    # Public listing links sent to customers (stock share). The web app serves /s/<token>.
    public_web_url: str = "http://localhost:3010"
    stock_share_ttl_days: int = 30
    dada_enabled: bool = True
    dada_stock_template: str = ""  # BSP-approved template for messages outside the session window
    # Hour-based next service: date estimate when only an hour-meter target is given.
    service_avg_hours_per_day: float = 4.0
    # Lead routing (design §3.3)
    lead_routing_sla_hours: float = 4.0  # business hours before re-route
    lead_routing_max_reroutes: int = 3
    lead_routing_candidates: int = 4  # ranked list kept per interest
    farmer_interest_daily_limit: int = 3
    # Riva agent
    agent_enabled: bool = True  # global kill switch (per-dealer: dealers.agent_enabled)
    agent_enqueue: bool = True  # dispatch Celery task from the webhook (sweep is the safety net)
    llm_provider: str = "fake"  # fake | anthropic | openai | openai_compatible
    # Used only when llm_provider is not fake. Works with OpenAI, OpenRouter, Groq,
    # DeepSeek, Together, and local servers (Ollama, vLLM, LM Studio).
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: str = ""
    llm_timeout_seconds: float = 30.0
    llm_max_retries: int = 2  # extra attempts after the first, on 429/5xx/network
    llm_json_mode: bool = True  # send response_format={"type":"json_object"}
    llm_temperature: float = 0.2
    llm_max_output_tokens: int = 700
    # model id -> {"in": USD per 1M prompt tokens, "out": USD per 1M completion tokens}
    llm_pricing: dict[str, dict[str, float]] = {}
    agent_model_cheap: str = "riva-cheap"
    agent_model_strong: str = "riva-strong"
    agent_min_confidence: float = 0.5
    agent_kb_low_confidence: float = 0.3  # top KB score below this routes to the strong model
    agent_history_turns: int = 8
    # Summarise older turns once this many have fallen out of the verbatim window.
    agent_summary_batch_turns: int = 8
    # LLM fallback (AGT-02): used only after the primary exhausts its own retries on a
    # transient failure (timeout / network / 429 / 5xx). Config errors never fall back.
    llm_fallback_enabled: bool = False
    llm_fallback_provider: str = ""  # anthropic | openai | openai_compatible
    llm_fallback_base_url: str = ""
    llm_fallback_api_key: str = ""
    # Optional model ids on the fallback vendor; empty = reuse the primary model ids
    # (two OpenAI-compatible endpoints serving the same models).
    llm_fallback_model_cheap: str = ""
    llm_fallback_model_strong: str = ""
    # Observability (AGT-07): Langfuse tracing. Off unless host + keys are configured.
    langfuse_host: str = ""
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    tracing_enabled: bool = True


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
