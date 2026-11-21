"""Authentication, session tokens and role-based access control.

Roles: ``client`` (creditor's staff), ``lawyer`` (signs documents), ``operator``
(runs the queue). Access tokens are short-lived JWTs in the Authorization header;
refresh tokens are opaque, rotated on every use, stored hashed, and delivered in an
HttpOnly cookie so page scripts can never read them.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, EmailStr
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from lfai_api.config import Settings
from lfai_api.db import RefreshTokenRow, UserRow
from lfai_api.ratelimit import RateLimiter
from lfai_api.security import (
    TokenError,
    create_access_token,
    decode_access_token,
    hash_password,
    hash_refresh_token,
    new_refresh_token,
    password_needs_rehash,
    verify_password,
)

REFRESH_COOKIE = "lfai_refresh"
REFRESH_COOKIE_PATH = "/api/v1/auth"
ROLES = ("client", "lawyer", "operator")


@dataclass(frozen=True)
class Principal:
    """The authenticated caller, derived from a verified access token."""

    user_id: uuid.UUID
    role: str
    organization_id: uuid.UUID | None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class MeResponse(BaseModel):
    user_id: uuid.UUID
    email: str
    role: str
    organization_id: uuid.UUID | None


def _unauthorized(detail: str = "Not authenticated") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def _session_factory(request: Request) -> async_sessionmaker[AsyncSession]:
    factory: async_sessionmaker[AsyncSession] = request.app.state.session_factory
    return factory


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async with _session_factory(request)() as session:
        yield session


SessionDep = Annotated[AsyncSession, Depends(get_session)]


def _settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def get_principal(request: Request) -> Principal:
    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise _unauthorized()
    try:
        claims = decode_access_token(token, secret=_settings(request).auth_secret)
        org = claims.get("org")
        return Principal(
            user_id=uuid.UUID(claims["sub"]),
            role=str(claims["role"]),
            organization_id=uuid.UUID(org) if org else None,
        )
    except (TokenError, KeyError, ValueError) as exc:
        raise _unauthorized("Invalid or expired token") from exc


PrincipalDep = Annotated[Principal, Depends(get_principal)]


def require_roles(*allowed: str) -> Callable[[Principal], Awaitable[Principal]]:
    """Dependency factory: 403 unless the caller's role is one of ``allowed``."""
    unknown = set(allowed) - set(ROLES)
    if unknown:
        raise ValueError(f"unknown roles: {sorted(unknown)}")

    async def dependency(principal: PrincipalDep) -> Principal:
        if principal.role not in allowed:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")
        return principal

    return dependency


def _now() -> datetime:
    return datetime.now(tz=UTC)


def _set_refresh_cookie(response: Response, raw: str, settings: Settings) -> None:
    response.set_cookie(
        REFRESH_COOKIE,
        raw,
        max_age=settings.auth_refresh_token_ttl_days * 86_400,
        httponly=True,
        secure=settings.is_production,
        samesite="strict",
        path=REFRESH_COOKIE_PATH,
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(REFRESH_COOKIE, path=REFRESH_COOKIE_PATH)


async def _issue_tokens(
    session: AsyncSession, user: UserRow, response: Response, settings: Settings
) -> TokenResponse:
    now = _now()
    raw, token_hash = new_refresh_token()
    session.add(
        RefreshTokenRow(
            id=uuid.uuid4(),
            user_id=user.id,
            token_hash=token_hash,
            expires_at=now + timedelta(days=settings.auth_refresh_token_ttl_days),
            created_at=now,
        )
    )
    await session.commit()
    _set_refresh_cookie(response, raw, settings)
    access = create_access_token(
        user_id=user.id,
        role=user.role,
        organization_id=user.organization_id,
        secret=settings.auth_secret,
        ttl_minutes=settings.auth_access_token_ttl_minutes,
        now=now,
    )
    return TokenResponse(
        access_token=access, expires_in=settings.auth_access_token_ttl_minutes * 60
    )


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
async def login(
    body: LoginRequest, request: Request, response: Response, session: SessionDep
) -> TokenResponse:
    settings = _settings(request)
    limiter: RateLimiter = request.app.state.rate_limiter
    email = body.email.lower()
    limit = settings.auth_login_rate_limit_per_minute
    allowed_ip = await limiter.hit(
        f"login:ip:{_client_ip(request)}", limit=limit * 3, window_seconds=60
    )
    allowed_acct = await limiter.hit(f"login:acct:{email}", limit=limit, window_seconds=60)
    if not (allowed_ip and allowed_acct):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many attempts, try again later",
            headers={"Retry-After": "60"},
        )

    user = (
        await session.execute(select(UserRow).where(UserRow.email == email))
    ).scalar_one_or_none()
    valid = verify_password(body.password, user.password_hash if user else None)
    if user is None or not valid or not user.is_active:
        raise _unauthorized("Invalid credentials")

    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(body.password)
    user.last_login_at = _now()
    return await _issue_tokens(session, user, response, settings)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    request: Request,
    response: Response,
    session: SessionDep,
    lfai_refresh: Annotated[str | None, Cookie()] = None,
) -> TokenResponse:
    if not lfai_refresh:
        raise _unauthorized("Missing refresh token")
    settings = _settings(request)
    now = _now()
    row = (
        await session.execute(
            select(RefreshTokenRow).where(
                RefreshTokenRow.token_hash == hash_refresh_token(lfai_refresh)
            )
        )
    ).scalar_one_or_none()
    if row is None:
        _clear_refresh_cookie(response)
        raise _unauthorized("Invalid refresh token")

    if row.revoked_at is not None:
        # A rotated-out token came back: treat as theft and burn every session of this user.
        await session.execute(
            update(RefreshTokenRow)
            .where(RefreshTokenRow.user_id == row.user_id, RefreshTokenRow.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        await session.commit()
        _clear_refresh_cookie(response)
        raise _unauthorized("Refresh token reuse detected")

    expires = row.expires_at if row.expires_at.tzinfo else row.expires_at.replace(tzinfo=UTC)
    user = await session.get(UserRow, row.user_id)
    if expires <= now or user is None or not user.is_active:
        _clear_refresh_cookie(response)
        raise _unauthorized("Invalid refresh token")

    row.revoked_at = now
    return await _issue_tokens(session, user, response, settings)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    response: Response,
    session: SessionDep,
    lfai_refresh: Annotated[str | None, Cookie()] = None,
) -> None:
    if lfai_refresh:
        await session.execute(
            update(RefreshTokenRow)
            .where(
                RefreshTokenRow.token_hash == hash_refresh_token(lfai_refresh),
                RefreshTokenRow.revoked_at.is_(None),
            )
            .values(revoked_at=_now())
        )
        await session.commit()
    _clear_refresh_cookie(response)


@router.get("/me", response_model=MeResponse)
async def me(principal: PrincipalDep, session: SessionDep) -> MeResponse:
    user = await session.get(UserRow, principal.user_id)
    if user is None or not user.is_active:
        raise _unauthorized("Account disabled")
    return MeResponse(
        user_id=user.id,
        email=user.email,
        role=user.role,
        organization_id=user.organization_id,
    )
