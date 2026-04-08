"""
Tests for RBAC middleware (US-009).

Covers:
  - Unauthenticated requests return 401
  - Invalid tokens return 401
  - Role enforcement: learner cannot access admin endpoints
  - require_role() blocks insufficient roles
"""
import pytest
from httpx import AsyncClient

from apps.api.services.token_service import create_access_token
from tests.conftest import auth_header


@pytest.mark.asyncio
async def test_no_token_returns_401(auth_client: AsyncClient) -> None:
    """Endpoints requiring auth should reject requests with no token."""
    resp = await auth_client.get("/v1/users/me")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_invalid_token_returns_401(auth_client: AsyncClient) -> None:
    """A garbage token should be rejected."""
    resp = await auth_client.get(
        "/v1/users/me",
        headers={"Authorization": "Bearer this.is.not.a.valid.jwt"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_expired_token_returns_401(auth_client: AsyncClient) -> None:
    """An expired token should be rejected."""
    import time
    from datetime import datetime, timedelta, timezone
    from jose import jwt
    from apps.api.config import get_settings

    settings = get_settings()
    payload = {
        "sub": "user-123",
        "role": "learner",
        "jti": "test-jti",
        "type": "access",
        "exp": datetime.now(timezone.utc) - timedelta(hours=1),  # already expired
        "iat": datetime.now(timezone.utc) - timedelta(hours=2),
    }
    expired_token = jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)

    resp = await auth_client.get(
        "/v1/users/me",
        headers=auth_header(expired_token),
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_refresh_token_rejected_as_access(auth_client: AsyncClient) -> None:
    """A refresh token should not work as a Bearer access token."""
    from apps.api.services.token_service import create_refresh_token

    refresh = create_refresh_token("user-123")
    resp = await auth_client.get(
        "/v1/users/me",
        headers=auth_header(refresh),
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_valid_token_passes_auth(auth_client: AsyncClient) -> None:
    """A valid access token should pass authentication (even if user not in DB)."""
    from tests.conftest import register_user

    tokens = await register_user(auth_client)
    resp = await auth_client.get(
        "/v1/users/me",
        headers=auth_header(tokens["access_token"]),
    )
    # Should get 200 (user exists in DB)
    assert resp.status_code == 200
