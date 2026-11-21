"""Application configuration loaded from environment variables.

In ``production`` the settings refuse to load if any secret is a development
default, if the auth secret is weak, or if CORS is not locked to https origins.
Failing at startup is intentional: a misconfigured production service must not
come up and serve client data.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Values shipped in .env.example / docker-compose / defaults below. None of them
# may appear in a production configuration.
DEV_DEFAULT_MARKERS: tuple[str, ...] = (
    "lfai_dev_password",
    "lfai_minio_dev",
    "lfai_minio_dev_secret",
    "change_me",
    "changeme",
    "dev-only",
)

MIN_AUTH_SECRET_LENGTH = 32
DEV_AUTH_SECRET = "dev-only-auth-secret-do-not-use-in-production-0000"


class ConfigurationError(ValueError):
    """Raised when production configuration is unsafe."""


class Settings(BaseSettings):
    """Runtime settings for the LFAI API service."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: Literal["development", "test", "production"] = "development"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    cors_origins: str = "http://localhost:3000"

    database_url: str = "postgresql+asyncpg://lfai:lfai_dev_password@postgres:5432/lfai"
    database_url_sync: str = "postgresql+psycopg://lfai:lfai_dev_password@postgres:5432/lfai"
    redis_url: str = "redis://redis:6379/0"

    s3_endpoint_url: str = "http://minio:9000"
    s3_access_key_id: str = "lfai_minio_dev"
    s3_secret_access_key: str = "lfai_minio_dev_secret"
    s3_bucket_name: str = "lfai-cases-dev"
    s3_region: str = "kz-almaty-dev"
    s3_sse_algorithm: str = "AES256"

    # Authentication
    auth_secret: str = DEV_AUTH_SECRET
    auth_access_token_ttl_minutes: int = 30
    auth_refresh_token_ttl_days: int = 14
    auth_login_rate_limit_per_minute: int = 10
    public_calc_rate_limit_per_minute: int = 30

    otel_service_name: str = "lfai-api"

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @model_validator(mode="after")
    def _enforce_production_guard(self) -> Settings:
        if self.is_production:
            problems = production_config_problems(self)
            if problems:
                raise ConfigurationError("Unsafe production configuration: " + "; ".join(problems))
        return self


def production_config_problems(settings: Settings) -> list[str]:
    """Return human-readable reasons a configuration is unsafe for production."""
    problems: list[str] = []

    secret_fields = {
        "DATABASE_URL": settings.database_url,
        "DATABASE_URL_SYNC": settings.database_url_sync,
        "REDIS_URL": settings.redis_url,
        "S3_ACCESS_KEY_ID": settings.s3_access_key_id,
        "S3_SECRET_ACCESS_KEY": settings.s3_secret_access_key,
        "S3_BUCKET_NAME": settings.s3_bucket_name,
        "S3_REGION": settings.s3_region,
        "AUTH_SECRET": settings.auth_secret,
    }
    for name, value in secret_fields.items():
        lowered = value.lower()
        if any(marker in lowered for marker in DEV_DEFAULT_MARKERS) or lowered.endswith("-dev"):
            problems.append(f"{name} contains a development default")

    if len(settings.auth_secret) < MIN_AUTH_SECRET_LENGTH:
        problems.append(f"AUTH_SECRET must be at least {MIN_AUTH_SECRET_LENGTH} characters")

    origins = settings.cors_origin_list
    if not origins:
        problems.append("CORS_ORIGINS must list at least one origin")
    for origin in origins:
        if origin == "*":
            problems.append("CORS_ORIGINS must not contain a wildcard")
        elif not origin.startswith("https://"):
            problems.append(f"CORS origin {origin!r} must use https")
        elif "localhost" in origin or "127.0.0.1" in origin:
            problems.append(f"CORS origin {origin!r} must not point to localhost")

    if settings.s3_endpoint_url.startswith("http://"):
        problems.append("S3_ENDPOINT_URL must use https")

    if settings.auth_access_token_ttl_minutes > 60:
        problems.append("AUTH_ACCESS_TOKEN_TTL_MINUTES must not exceed 60")

    return problems


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
