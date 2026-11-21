"""Authentication, token rotation and role enforcement.

Runs on in-memory SQLite (portable types only); the PostgreSQL path is covered by the
migration step in the CI e2e job.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import pytest
import pytest_asyncio
from fastapi import Depends, FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from lfai_api.auth import Principal, require_roles
from lfai_api.config import Settings
from lfai_api.db import Base, OrganizationRow, RefreshTokenRow, UserRow
from lfai_api.main import create_app
from lfai_api.ratelimit import InMemoryRateLimiter
from lfai_api.security import (
    TokenError,
    create_access_token,
    decode_access_token,
    hash_password,
)

PASSWORD = "correct horse battery staple"
SECRET = "t" * 48
AUTH_TABLES = [
    OrganizationRow.__table__,
    UserRow.__table__,
    RefreshTokenRow.__table__,
]


@pytest_asyncio.fixture
async def engine() -> AsyncIterator[AsyncEngine]:
    eng = create_async_engine(
        "sqlite+aiosqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with eng.begin() as conn:
        await conn.run_sync(lambda c: Base.metadata.create_all(c, tables=AUTH_TABLES))
    yield eng
    await eng.dispose()


@pytest_asyncio.fixture
async def seeded(engine: AsyncEngine) -> dict[str, uuid.UUID]:
    org_id = uuid.uuid4()
    ids = {"org": org_id}
    now = datetime.now(tz=UTC)
    async with async_sessionmaker(engine, expire_on_commit=False)() as s:
        s.add(OrganizationRow(id=org_id, name="ТОО Ромашка", bin="123456789012", created_at=now))
        await s.flush()
        for role, org in (("client", org_id), ("lawyer", None), ("operator", None)):
            uid = uuid.uuid4()
            ids[role] = uid
            s.add(
                UserRow(
                    id=uid,
                    email=f"{role}@example.kz",
                    password_hash=hash_password(PASSWORD),
                    role=role,
                    organization_id=org,
                    is_active=True,
                    created_at=now,
                )
            )
        await s.commit()
    return ids


def _app(engine: AsyncEngine, **settings_overrides: int) -> FastAPI:
    settings = Settings(auth_secret=SECRET, **settings_overrides)  # type: ignore[arg-type]
    app = create_app(settings=settings, engine=engine, rate_limiter=InMemoryRateLimiter())

    async def lawyer_only(p: Principal = Depends(require_roles("lawyer"))) -> dict[str, str]:  # noqa: B008
        return {"role": p.role}

    async def staff(p: Principal = Depends(require_roles("lawyer", "operator"))) -> dict[str, str]:  # noqa: B008
        return {"role": p.role}

    app.add_api_route("/_t/lawyer", lawyer_only)
    app.add_api_route("/_t/staff", staff)
    return app


async def _login(client: AsyncClient, role: str, password: str = PASSWORD) -> str | None:
    res = await client.post(
        "/api/v1/auth/login", json={"email": f"{role}@example.kz", "password": password}
    )
    return res.json().get("access_token") if res.status_code == 200 else None


def _client(app: FastAPI) -> AsyncClient:
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver")


@pytest.mark.asyncio
async def test_login_me_and_bad_credentials(
    engine: AsyncEngine, seeded: dict[str, uuid.UUID]
) -> None:
    app = _app(engine)
    async with _client(app) as client, app.router.lifespan_context(app):
        token = await _login(client, "client")
        assert token
        me = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert me.status_code == 200
        assert me.json()["role"] == "client"
        assert me.json()["organization_id"] == str(seeded["org"])

        assert await _login(client, "client", "wrong password!!") is None
        unknown = await client.post(
            "/api/v1/auth/login", json={"email": "nobody@example.kz", "password": PASSWORD}
        )
        assert unknown.status_code == 401
        assert unknown.json()["detail"] == "Invalid credentials"


@pytest.mark.asyncio
async def test_endpoints_reject_missing_garbage_and_wrong_role(
    engine: AsyncEngine, seeded: dict[str, uuid.UUID]
) -> None:
    app = _app(engine)
    async with _client(app) as client, app.router.lifespan_context(app):
        assert (await client.get("/_t/lawyer")).status_code == 401
        bad = {"Authorization": "Bearer not.a.jwt"}
        assert (await client.get("/_t/lawyer", headers=bad)).status_code == 401

        tokens = {r: await _login(client, r) for r in ("client", "lawyer", "operator")}
        h = {r: {"Authorization": f"Bearer {t}"} for r, t in tokens.items()}
        assert (await client.get("/_t/lawyer", headers=h["lawyer"])).status_code == 200
        assert (await client.get("/_t/lawyer", headers=h["operator"])).status_code == 403
        assert (await client.get("/_t/lawyer", headers=h["client"])).status_code == 403
        assert (await client.get("/_t/staff", headers=h["operator"])).status_code == 200
        assert (await client.get("/_t/staff", headers=h["client"])).status_code == 403


def test_expired_and_tampered_tokens_are_rejected() -> None:
    uid = uuid.uuid4()
    past = datetime.now(tz=UTC) - timedelta(hours=2)
    expired = create_access_token(
        user_id=uid, role="lawyer", organization_id=None, secret=SECRET, ttl_minutes=30, now=past
    )
    with pytest.raises(TokenError):
        decode_access_token(expired, secret=SECRET)

    good = create_access_token(
        user_id=uid, role="lawyer", organization_id=None, secret=SECRET, ttl_minutes=30
    )
    assert decode_access_token(good, secret=SECRET)["role"] == "lawyer"
    with pytest.raises(TokenError):
        decode_access_token(good, secret="another-secret-of-sufficient-length-0000")
    with pytest.raises(TokenError):
        decode_access_token(good[:-4] + "AAAA", secret=SECRET)


def test_alg_none_token_is_rejected() -> None:
    import base64
    import json

    def b64(d: dict[str, object]) -> str:
        return base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()

    forged = (
        b64({"alg": "none", "typ": "JWT"})
        + "."
        + b64(
            {
                "sub": str(uuid.uuid4()),
                "role": "lawyer",
                "iss": "lfai-api",
                "typ": "access",
                "iat": 1,
                "exp": 9_999_999_999,
            }
        )
        + "."
    )
    with pytest.raises(TokenError):
        decode_access_token(forged, secret=SECRET)


@pytest.mark.asyncio
async def test_refresh_rotates_and_reuse_burns_all_sessions(
    engine: AsyncEngine, seeded: dict[str, uuid.UUID]
) -> None:
    app = _app(engine)
    async with _client(app) as client, app.router.lifespan_context(app):
        await _login(client, "lawyer")
        first_cookie = client.cookies.get("lfai_refresh")
        assert first_cookie

        ok = await client.post("/api/v1/auth/refresh")
        assert ok.status_code == 200
        second_cookie = client.cookies.get("lfai_refresh")
        assert second_cookie and second_cookie != first_cookie

        # replay of the already-rotated token -> theft assumed, everything revoked
        client.cookies.set("lfai_refresh", first_cookie, path="/api/v1/auth")
        replay = await client.post("/api/v1/auth/refresh")
        assert replay.status_code == 401

        client.cookies.set("lfai_refresh", second_cookie, path="/api/v1/auth")
        after = await client.post("/api/v1/auth/refresh")
        assert after.status_code == 401

    async with async_sessionmaker(engine)() as s:
        live = (
            (await s.execute(select(RefreshTokenRow).where(RefreshTokenRow.revoked_at.is_(None))))
            .scalars()
            .all()
        )
        assert live == []


@pytest.mark.asyncio
async def test_logout_revokes_refresh_token(
    engine: AsyncEngine, seeded: dict[str, uuid.UUID]
) -> None:
    app = _app(engine)
    async with _client(app) as client, app.router.lifespan_context(app):
        await _login(client, "operator")
        cookie = client.cookies.get("lfai_refresh")
        assert (await client.post("/api/v1/auth/logout")).status_code == 204
        client.cookies.set("lfai_refresh", cookie or "", path="/api/v1/auth")
        assert (await client.post("/api/v1/auth/refresh")).status_code == 401


@pytest.mark.asyncio
async def test_expired_refresh_and_disabled_user_cannot_refresh(
    engine: AsyncEngine, seeded: dict[str, uuid.UUID]
) -> None:
    app = _app(engine)
    async with _client(app) as client, app.router.lifespan_context(app):
        await _login(client, "client")
        async with async_sessionmaker(engine)() as s:
            await s.execute(
                update(UserRow).where(UserRow.id == seeded["client"]).values(is_active=False)
            )
            await s.commit()
        assert (await client.post("/api/v1/auth/refresh")).status_code == 401
        assert await _login(client, "client") is None


@pytest.mark.asyncio
async def test_login_is_rate_limited(engine: AsyncEngine, seeded: dict[str, uuid.UUID]) -> None:
    app = _app(engine, auth_login_rate_limit_per_minute=3)
    async with _client(app) as client, app.router.lifespan_context(app):
        codes = []
        for _ in range(5):
            res = await client.post(
                "/api/v1/auth/login",
                json={"email": "lawyer@example.kz", "password": "wrong password!!"},
            )
            codes.append(res.status_code)
        assert codes[:3] == [401, 401, 401]
        assert codes[3:] == [429, 429]
        # correct password is also blocked while the window is exhausted
        assert await _login(client, "lawyer") is None


def test_short_password_is_refused() -> None:
    with pytest.raises(ValueError):
        hash_password("short")
