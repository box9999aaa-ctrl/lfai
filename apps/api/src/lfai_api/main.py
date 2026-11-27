"""FastAPI application entrypoint for Phase 0."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncEngine

from lfai_api.auth import router as auth_router
from lfai_api.cases import router as cases_router
from lfai_api.config import Settings, get_settings
from lfai_api.db import build_engine, build_session_factory
from lfai_api.health import HealthResponse, run_all_health_checks
from lfai_api.public import router as public_router
from lfai_api.ratelimit import InMemoryRateLimiter, RateLimiter, RedisRateLimiter
from lfai_api.telemetry import init_telemetry
from lfai_schema import CASE_SCHEMA_VERSION, CaseCard


def create_app(
    settings: Settings | None = None,
    engine: AsyncEngine | None = None,
    rate_limiter: RateLimiter | None = None,
) -> FastAPI:
    resolved_settings = settings or get_settings()
    tracer = init_telemetry(resolved_settings.otel_service_name)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        owned_engine = engine or build_engine(resolved_settings.database_url)
        app.state.engine = owned_engine
        app.state.session_factory = build_session_factory(owned_engine)
        app.state.settings = resolved_settings
        limiter: RateLimiter = rate_limiter or RedisRateLimiter(
            resolved_settings.redis_url, fallback=InMemoryRateLimiter()
        )
        app.state.rate_limiter = limiter
        try:
            yield
        finally:
            if isinstance(limiter, RedisRateLimiter):
                await limiter.aclose()
            if engine is None:
                await owned_engine.dispose()

    app = FastAPI(
        title="LFAI API",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Accept"],
        # Lets the browser read how long to wait after a 429.
        expose_headers=["Retry-After"],
    )
    app.include_router(auth_router)
    app.include_router(cases_router)
    app.include_router(public_router)

    @app.get("/api/v1/live")
    async def live() -> dict[str, str]:
        return {"status": "live", "schema_version": CASE_SCHEMA_VERSION}

    @app.get("/api/v1/health", response_model=HealthResponse)
    async def health() -> JSONResponse:
        with tracer.start_as_current_span("health_check"):
            result = await run_all_health_checks(
                app.state.settings,
                app.state.engine,
                CASE_SCHEMA_VERSION,
            )
        status_code = 200 if result.status == "ok" else 503
        return JSONResponse(status_code=status_code, content=result.model_dump(mode="json"))

    @app.get("/api/v1/schema/case-card")
    async def case_card_schema() -> dict[str, Any]:
        return {
            "schema_version": CASE_SCHEMA_VERSION,
            "json_schema": CaseCard.model_json_schema(),
        }

    return app


app = create_app()
