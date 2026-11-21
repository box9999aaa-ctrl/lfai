"""Production configuration guard: unsafe settings must fail at startup."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from lfai_api.config import Settings, production_config_problems

STRONG_SECRET = "x" * 48


def _prod_kwargs(**overrides: str | int) -> dict[str, str | int]:
    base: dict[str, str | int] = {
        "environment": "production",
        "database_url": "postgresql+asyncpg://lfai:Zq81kPw0Rt@db.kz.example:5432/lfai",
        "database_url_sync": "postgresql+psycopg://lfai:Zq81kPw0Rt@db.kz.example:5432/lfai",
        "redis_url": "rediss://:Rk29xLm@cache.kz.example:6379/0",
        "s3_endpoint_url": "https://s3.kz.example",
        "s3_access_key_id": "AKIA-PROD-ACCESS",
        "s3_secret_access_key": "Pq77vNb3XcYd90",
        "s3_bucket_name": "lfai-cases-prod",
        "s3_region": "kz-astana-1",
        "auth_secret": STRONG_SECRET,
        "cors_origins": "https://app.lfai.example",
    }
    base.update(overrides)
    return base


def test_development_defaults_are_allowed() -> None:
    assert Settings().environment == "development"


def test_valid_production_config_loads() -> None:
    settings = Settings(**_prod_kwargs())  # type: ignore[arg-type]
    assert settings.is_production
    assert production_config_problems(settings) == []


def test_production_with_all_defaults_refuses_to_start() -> None:
    with pytest.raises(ValidationError) as exc:
        Settings(environment="production")
    message = str(exc.value)
    assert "DATABASE_URL" in message
    assert "AUTH_SECRET" in message


@pytest.mark.parametrize(
    ("override", "fragment"),
    [
        ({"auth_secret": "short"}, "at least 32"),
        ({"cors_origins": "*"}, "wildcard"),
        ({"cors_origins": "http://app.lfai.example"}, "https"),
        ({"cors_origins": "https://localhost:3000"}, "localhost"),
        ({"cors_origins": ""}, "at least one origin"),
        ({"s3_endpoint_url": "http://s3.kz.example"}, "S3_ENDPOINT_URL"),
        ({"s3_secret_access_key": "lfai_minio_dev_secret"}, "S3_SECRET_ACCESS_KEY"),
        (
            {"database_url": "postgresql+asyncpg://lfai:lfai_dev_password@db:5432/lfai"},
            "DATABASE_URL",
        ),
        ({"auth_access_token_ttl_minutes": 600}, "TTL"),
    ],
)
def test_each_unsafe_value_is_rejected(override: dict[str, str | int], fragment: str) -> None:
    with pytest.raises(ValidationError) as exc:
        Settings(**_prod_kwargs(**override))  # type: ignore[arg-type]
    assert fragment in str(exc.value)
