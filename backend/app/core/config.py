"""Application configuration loaded from environment variables."""

from functools import lru_cache

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # --- App ---
    app_name: str = "Data Analysis Agent API"
    cors_origins: list[str] = ["http://localhost:5173"]

    # --- Database (Postgres) ---
    # Same model as docker-compose: the DSN is built from the POSTGRES_* parts.
    # A full DATABASE_URL, if provided, takes precedence over the parts.
    postgres_user: str = "postgres"
    postgres_password: str = "postgres"
    postgres_db: str = "app"
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    database_url_override: str | None = Field(default=None, alias="DATABASE_URL")

    @computed_field
    @property
    def database_url(self) -> str:
        if self.database_url_override:
            return self.database_url_override
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    # --- Object storage (S3 / MinIO) ---
    s3_endpoint_url: str | None = "http://localhost:9000"  # None => real AWS S3
    s3_region: str = "us-east-1"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"
    s3_bucket: str = "csv-uploads"

    # --- Agent / chat ---
    # How many of the most recent messages are sent to the agent as context.
    chat_history_window: int = 10
    # LLM model id (pydantic-ai form, e.g. "anthropic:claude-haiku-4-5-...").
    model: str = "anthropic:claude-haiku-4-5-20251001"
    # Anthropic API key. Read from .env / environment; injected into the agent's
    # provider explicitly (rather than relying on a global os.environ).
    anthropic_api_key: str | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()
