"""Infrastructure health checks for PostgreSQL (+ pgvector), Redis, and S3."""

from __future__ import annotations

import asyncio
import time
from datetime import UTC, datetime
from typing import Literal

import boto3
import redis.asyncio as aioredis
from botocore.config import Config as BotoConfig
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from lfai_api.config import Settings


class DependencyStatus(BaseModel):
    """Health and latency result for a single infrastructure dependency."""

    ok: bool
    latency_ms: float
    detail: str


class HealthResponse(BaseModel):
    """Aggregated Phase 0 readiness payload."""

    status: Literal["ok", "degraded"]
    schema_version: str
    checked_at: datetime
    dependencies: dict[str, DependencyStatus]


async def _probe_postgres(engine: AsyncEngine) -> bool:
    async with engine.connect() as conn:
        result = await conn.execute(
            text("SELECT extname FROM pg_extension WHERE extname = 'vector'")
        )
        return result.scalar_one_or_none() == "vector"


async def check_postgres(engine: AsyncEngine) -> DependencyStatus:
    started = time.perf_counter()
    try:
        has_vector = await asyncio.wait_for(_probe_postgres(engine), timeout=1.5)
        elapsed = round((time.perf_counter() - started) * 1000, 2)
        if not has_vector:
            return DependencyStatus(
                ok=False,
                latency_ms=elapsed,
                detail="pgvector extension missing",
            )
        return DependencyStatus(ok=True, latency_ms=elapsed, detail="connected (pgvector active)")
    except Exception as exc:
        elapsed = round((time.perf_counter() - started) * 1000, 2)
        return DependencyStatus(ok=False, latency_ms=elapsed, detail=type(exc).__name__)


async def check_redis(redis_url: str) -> DependencyStatus:
    started = time.perf_counter()
    client = aioredis.from_url(  # type: ignore[no-untyped-call]
        redis_url, socket_connect_timeout=1.5, socket_timeout=1.5
    )
    try:
        pong = await asyncio.wait_for(client.ping(), timeout=1.5)
        elapsed = round((time.perf_counter() - started) * 1000, 2)
        return DependencyStatus(
            ok=bool(pong),
            latency_ms=elapsed,
            detail="pong" if pong else "no pong",
        )
    except Exception as exc:
        elapsed = round((time.perf_counter() - started) * 1000, 2)
        return DependencyStatus(ok=False, latency_ms=elapsed, detail=type(exc).__name__)
    finally:
        await client.aclose()


def _probe_s3_sync(settings: Settings) -> str:
    client = boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint_url,
        aws_access_key_id=settings.s3_access_key_id,
        aws_secret_access_key=settings.s3_secret_access_key,
        region_name=settings.s3_region,
        config=BotoConfig(connect_timeout=1, read_timeout=1, retries={"max_attempts": 1}),
    )
    client.head_bucket(Bucket=settings.s3_bucket_name)
    return f"bucket {settings.s3_bucket_name} accessible"


async def check_s3(settings: Settings) -> DependencyStatus:
    started = time.perf_counter()
    try:
        detail = await asyncio.wait_for(asyncio.to_thread(_probe_s3_sync, settings), timeout=1.5)
        elapsed = round((time.perf_counter() - started) * 1000, 2)
        return DependencyStatus(ok=True, latency_ms=elapsed, detail=detail)
    except Exception as exc:
        elapsed = round((time.perf_counter() - started) * 1000, 2)
        return DependencyStatus(ok=False, latency_ms=elapsed, detail=type(exc).__name__)


async def run_all_health_checks(
    settings: Settings, engine: AsyncEngine, schema_version: str
) -> HealthResponse:
    pg_res, redis_res, s3_res = await asyncio.gather(
        check_postgres(engine),
        check_redis(settings.redis_url),
        check_s3(settings),
    )
    deps = {
        "postgres": pg_res,
        "redis": redis_res,
        "s3": s3_res,
    }
    all_ok = all(dep.ok for dep in deps.values())
    return HealthResponse(
        status="ok" if all_ok else "degraded",
        schema_version=schema_version,
        checked_at=datetime.now(tz=UTC),
        dependencies=deps,
    )
