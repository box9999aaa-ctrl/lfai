"""Minimal ARQ worker configuration for Phase 0."""

from __future__ import annotations

from typing import Any, ClassVar

from arq.connections import RedisSettings
from pydantic_settings import BaseSettings, SettingsConfigDict

from lfai_schema import CASE_SCHEMA_VERSION


class WorkerEnv(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    redis_url: str = "redis://redis:6379/0"


async def health_ping(_ctx: dict[str, Any]) -> dict[str, str]:
    """Idempotent smoke task verifying ARQ worker execution."""
    return {"status": "pong", "schema_version": CASE_SCHEMA_VERSION}


class WorkerSettings:
    functions: ClassVar[list[Any]] = [health_ping]
    redis_settings = RedisSettings.from_dsn(WorkerEnv().redis_url)
