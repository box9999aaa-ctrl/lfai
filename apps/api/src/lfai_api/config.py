"""Application configuration loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for the LFAI API service."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = "development"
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

    otel_service_name: str = "lfai-api"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
