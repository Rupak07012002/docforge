from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    api_env: str = "development"
    database_url: str = "postgresql+psycopg://docforge:docforge@localhost:5432/docforge"
    redis_url: str = "redis://localhost:6379/0"

    langfuse_public_key: str = "pk-lf-docforge-dev"
    langfuse_secret_key: str = "sk-lf-docforge-dev"
    langfuse_host: str = "http://localhost:3001"

    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"

    github_token: str | None = None
    github_webhook_secret: str | None = None
    linear_webhook_secret: str | None = None

    litellm_api_base: str = "http://localhost:4000"
    litellm_api_key: str = "sk-litellm-dev"
    litellm_embedding_model: str = "embed"
    litellm_reasoning_model: str = "reasoning"
    litellm_draft_model: str = "draft"
    litellm_classify_model: str = "classify"
    embedding_dim: int = 1536

    cors_origins: list[str] = ["http://localhost:3000"]


settings = Settings()
