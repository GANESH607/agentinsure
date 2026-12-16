"""Environment-based settings shared by application services."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration loaded from environment variables."""

    database_url: str = (
        "postgresql+psycopg://agentinsure:change-me-locally@localhost:5432/agentinsure"
    )
    log_level: str = "INFO"
    environment: str = "development"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    faiss_index_dir: str = "data/faiss"
    raw_policy_dir: str = "data/raw/policies"
    llm_provider: str = "openai-compatible"
    llm_api_key: str | None = None
    llm_base_url: str | None = None
    llm_model: str | None = None
    rec_alpha: float = 0.40
    rec_beta: float = 0.30
    rec_gamma: float = 0.20
    rec_delta: float = 0.10
    evaluator_min_overlap: float = 0.45
    evaluator_max_retries: int = 2
    voice_stt_model: str = "base"
    voice_stt_device: str = "cpu"
    voice_tts_voice: str = "en-US-AriaNeural"
    orchestrator_max_steps: int = 8
    orchestrator_timeout_seconds: float = 30.0
    orchestrator_max_retries: int = 2
    auth_secret_key: str = "change-me-auth-secret-in-env"
    auth_token_ttl_hours: int = 24
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_from_email: str | None = None
    smtp_use_tls: bool = True
    smtp_dev_fallback: bool = False

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()


settings = get_settings()
