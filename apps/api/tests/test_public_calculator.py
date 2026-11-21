"""Public calculator endpoint: validation, correctness, rate limit, no auth."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine

from lfai_api import public
from lfai_api.config import Settings
from lfai_api.main import create_app
from lfai_api.ratelimit import InMemoryRateLimiter

TODAY = date(2026, 11, 21)


@pytest.fixture(autouse=True)
def fixed_today(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(public, "today_kz", lambda: TODAY)


def _app(limit: int = 30) -> object:
    return create_app(
        settings=Settings(public_calc_rate_limit_per_minute=limit),
        engine=AsyncMock(spec=AsyncEngine),
        rate_limiter=InMemoryRateLimiter(),
    )


async def _post(app: object, payload: dict[str, object]) -> object:
    async with (
        AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client,  # type: ignore[arg-type]
        app.router.lifespan_context(app),  # type: ignore[attr-defined]
    ):
        return await client.post("/api/v1/public/calculate", json=payload)


@pytest.mark.asyncio
async def test_anonymous_calculation_matches_hand_computation() -> None:
    res = await _post(
        _app(),
        {
            "debt_amount": "3000000",
            "due_date": "2026-09-01",
            "penalty_rate_percent_per_day": "0.1",
            "penalty_cap_percent": "10",
            "paid_amount": "1000000",
            "paid_date": "2026-10-01",
        },
    )
    assert res.status_code == 200  # type: ignore[attr-defined]
    body = res.json()  # type: ignore[attr-defined]
    result = body["result"]
    assert result["penalty"]["total"] == "191000.00"
    assert result["claim_amount"] == "2191000.00"
    assert result["duty"]["amount"] == "65730"
    assert result["earliest_limitation"]["deadline"] == "2029-09-01"
    assert "не юридическая консультация" in body["disclaimer"]


@pytest.mark.asyncio
async def test_without_penalty_terms_only_principal_and_duty() -> None:
    res = await _post(_app(), {"debt_amount": "1000000", "due_date": "2026-10-01"})
    assert res.status_code == 200  # type: ignore[attr-defined]
    result = res.json()["result"]  # type: ignore[attr-defined]
    assert result["penalty"] is None
    assert result["duty"]["amount"] == "30000"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "payload",
    [
        {"debt_amount": "-5", "due_date": "2026-10-01"},
        {"debt_amount": "0", "due_date": "2026-10-01"},
        {"debt_amount": "1e30", "due_date": "2026-10-01"},
        {"debt_amount": "100", "due_date": "1990-01-01"},
        {"debt_amount": "100", "due_date": "2099-01-01"},
        {"debt_amount": "100", "due_date": "not-a-date"},
        {"debt_amount": "100", "due_date": "2026-10-01", "penalty_rate_percent_per_day": "150"},
        {"debt_amount": "100", "due_date": "2026-10-01", "paid_amount": "10"},
        {"debt_amount": "100.123", "due_date": "2026-10-01"},
        {"debt_amount": "100", "due_date": "2026-10-01", "plaintiff": "robot"},
    ],
)
async def test_bad_input_is_rejected_with_422(payload: dict[str, object]) -> None:
    res = await _post(_app(), payload)
    assert res.status_code == 422  # type: ignore[attr-defined]


@pytest.mark.asyncio
async def test_public_calculator_is_rate_limited() -> None:
    app = _app(limit=2)
    codes = [
        (await _post(app, {"debt_amount": "100", "due_date": "2026-10-01"})).status_code  # type: ignore[attr-defined]
        for _ in range(4)
    ]
    assert codes == [200, 200, 429, 429]


@pytest.mark.asyncio
async def test_retry_after_is_readable_by_the_browser() -> None:
    """A cross-origin page can only read Retry-After if CORS exposes it."""
    app = _app(limit=1)
    async with (
        AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client,  # type: ignore[arg-type]
        app.router.lifespan_context(app),  # type: ignore[attr-defined]
    ):
        headers = {"Origin": "http://localhost:3000"}
        payload = {"debt_amount": "100", "due_date": "2026-10-01"}
        await client.post("/api/v1/public/calculate", json=payload, headers=headers)
        limited = await client.post("/api/v1/public/calculate", json=payload, headers=headers)
    assert limited.status_code == 429
    assert limited.headers["retry-after"] == "60"
    assert "retry-after" in limited.headers["access-control-expose-headers"].lower()
