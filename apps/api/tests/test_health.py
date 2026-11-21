"""Smoke tests for Phase 0 FastAPI endpoints."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine

from lfai_api import health as health_module
from lfai_api.config import Settings
from lfai_api.main import create_app
from lfai_schema import CASE_SCHEMA_VERSION


@pytest.mark.asyncio
async def test_live_and_schema_endpoints() -> None:
    app = create_app(settings=Settings(), engine=AsyncMock(spec=AsyncEngine))
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        live_res = await client.get("/api/v1/live")
        assert live_res.status_code == 200
        assert live_res.json() == {"status": "live", "schema_version": CASE_SCHEMA_VERSION}

        schema_res = await client.get("/api/v1/schema/case-card")
        assert schema_res.status_code == 200
        payload = schema_res.json()
        assert payload["schema_version"] == CASE_SCHEMA_VERSION
        assert payload["json_schema"]["title"] == "CaseCard"


@pytest.mark.asyncio
async def test_health_endpoint_ok_and_degraded(monkeypatch: pytest.MonkeyPatch) -> None:
    async def _ok_health(
        _settings: Settings, _engine: AsyncEngine, schema_version: str
    ) -> health_module.HealthResponse:
        return health_module.HealthResponse(
            status="ok",
            schema_version=schema_version,
            checked_at=datetime(2026, 11, 20, 12, 0, tzinfo=UTC),
            dependencies={
                "postgres": health_module.DependencyStatus(
                    ok=True, latency_ms=1.2, detail="connected (pgvector active)"
                ),
                "redis": health_module.DependencyStatus(ok=True, latency_ms=0.8, detail="pong"),
                "s3": health_module.DependencyStatus(
                    ok=True, latency_ms=2.1, detail="bucket lfai-cases-dev accessible"
                ),
            },
        )

    monkeypatch.setattr("lfai_api.main.run_all_health_checks", _ok_health)
    app = create_app(settings=Settings(), engine=AsyncMock(spec=AsyncEngine))

    async with (
        AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://testserver",
        ) as client,
        app.router.lifespan_context(app),
    ):
        res = await client.get("/api/v1/health")
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == "ok"
        assert data["dependencies"]["postgres"]["ok"] is True

    async def _degraded_health(
        _settings: Settings, _engine: AsyncEngine, schema_version: str
    ) -> health_module.HealthResponse:
        return health_module.HealthResponse(
            status="degraded",
            schema_version=schema_version,
            checked_at=datetime(2026, 11, 20, 12, 0, tzinfo=UTC),
            dependencies={
                "postgres": health_module.DependencyStatus(
                    ok=False, latency_ms=1.0, detail="ConnectionRefusedError"
                ),
                "redis": health_module.DependencyStatus(ok=True, latency_ms=0.8, detail="pong"),
                "s3": health_module.DependencyStatus(
                    ok=True, latency_ms=2.1, detail="bucket lfai-cases-dev accessible"
                ),
            },
        )

    monkeypatch.setattr("lfai_api.main.run_all_health_checks", _degraded_health)
    async with (
        AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://testserver",
        ) as client,
        app.router.lifespan_context(app),
    ):
        res = await client.get("/api/v1/health")
        assert res.status_code == 503
        assert res.json()["status"] == "degraded"
