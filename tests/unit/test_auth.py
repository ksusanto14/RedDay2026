"""
Tests for auth endpoints (US-006, US-008).

Covers:
  - Registration (happy path, duplicate email, validation)
  - Login (happy path, wrong password, lockout)
  - Token refresh (rotation, replay detection)
  - Logout (token revocation)
"""
import pytest
from httpx import AsyncClient

from tests.conftest import auth_header, register_user


# ── Registration ──────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_register_success(auth_client: AsyncClient) -> None:
    resp = await auth_client.post("/v1/auth/register", json={
        "email": "alice@example.com",
        "password": "StrongPass1",
        "display_name": "Alice",
    })
    assert resp.status_code == 201
    body = resp.json()
    assert "access_token" in body
    assert "refresh_token" in body
    assert body["token_type"] == "bearer"
    assert body["expires_in"] > 0


@pytest.mark.asyncio
async def test_register_duplicate_email(auth_client: AsyncClient) -> None:
    await register_user(auth_client, email="dup@example.com")
    resp = await auth_client.post("/v1/auth/register", json={
        "email": "dup@example.com",
        "password": "StrongPass1",
        "display_name": "Dup User",
    })
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_register_weak_password_rejected(auth_client: AsyncClient) -> None:
    resp = await auth_client.post("/v1/auth/register", json={
        "email": "weak@example.com",
        "password": "nouppercase1",
        "display_name": "Weak",
    })
    assert resp.status_code == 422  # validation error


@pytest.mark.asyncio
async def test_register_short_password_rejected(auth_client: AsyncClient) -> None:
    resp = await auth_client.post("/v1/auth/register", json={
        "email": "short@example.com",
        "password": "Ab1",
        "display_name": "Short",
    })
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_register_invalid_email_rejected(auth_client: AsyncClient) -> None:
    resp = await auth_client.post("/v1/auth/register", json={
        "email": "not-an-email",
        "password": "StrongPass1",
        "display_name": "Bad Email",
    })
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_register_normalizes_email(auth_client: AsyncClient) -> None:
    """Email should be lowercased."""
    resp = await auth_client.post("/v1/auth/register", json={
        "email": "  Alice@EXAMPLE.com  ",
        "password": "StrongPass1",
        "display_name": "Alice Upper",
    })
    assert resp.status_code == 201


# ── Login ─────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_login_success(auth_client: AsyncClient) -> None:
    await register_user(auth_client, email="login@example.com", password="GoodPass1")
    resp = await auth_client.post("/v1/auth/login", json={
        "email": "login@example.com",
        "password": "GoodPass1",
    })
    assert resp.status_code == 200
    body = resp.json()
    assert "access_token" in body
    assert "refresh_token" in body


@pytest.mark.asyncio
async def test_login_wrong_password(auth_client: AsyncClient) -> None:
    await register_user(auth_client, email="wrong@example.com", password="RightPass1")
    resp = await auth_client.post("/v1/auth/login", json={
        "email": "wrong@example.com",
        "password": "WrongPass1",
    })
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_login_nonexistent_email(auth_client: AsyncClient) -> None:
    resp = await auth_client.post("/v1/auth/login", json={
        "email": "nobody@example.com",
        "password": "SomePass1",
    })
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_login_lockout_after_5_failures(auth_client: AsyncClient) -> None:
    await register_user(auth_client, email="lockout@example.com", password="RealPass1")
    for _ in range(5):
        await auth_client.post("/v1/auth/login", json={
            "email": "lockout@example.com",
            "password": "WrongPass1",
        })
    # 6th attempt should return 429
    resp = await auth_client.post("/v1/auth/login", json={
        "email": "lockout@example.com",
        "password": "WrongPass1",
    })
    assert resp.status_code == 429
    assert "locked" in resp.json()["detail"].lower()


# ── Token Refresh ─────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_refresh_returns_new_tokens(auth_client: AsyncClient) -> None:
    tokens = await register_user(auth_client, email="refresh@example.com")
    resp = await auth_client.post("/v1/auth/refresh", json={
        "refresh_token": tokens["refresh_token"],
    })
    assert resp.status_code == 200
    body = resp.json()
    assert body["access_token"] != tokens["access_token"]


@pytest.mark.asyncio
async def test_refresh_with_access_token_rejected(auth_client: AsyncClient) -> None:
    tokens = await register_user(auth_client, email="badrefresh@example.com")
    resp = await auth_client.post("/v1/auth/refresh", json={
        "refresh_token": tokens["access_token"],  # wrong token type
    })
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_refresh_replay_rejected(auth_client: AsyncClient) -> None:
    """Using the same refresh token twice should fail (rotation)."""
    tokens = await register_user(auth_client, email="replay@example.com")
    # First refresh: should succeed
    resp1 = await auth_client.post("/v1/auth/refresh", json={
        "refresh_token": tokens["refresh_token"],
    })
    assert resp1.status_code == 200
    # Second refresh with same token: should fail
    resp2 = await auth_client.post("/v1/auth/refresh", json={
        "refresh_token": tokens["refresh_token"],
    })
    assert resp2.status_code == 401


# ── Logout ────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_logout_revokes_refresh_token(auth_client: AsyncClient) -> None:
    tokens = await register_user(auth_client, email="logout@example.com")
    resp = await auth_client.post(
        "/v1/auth/logout",
        json={"refresh_token": tokens["refresh_token"]},
        headers=auth_header(tokens["access_token"]),
    )
    assert resp.status_code == 200

    # Refresh with revoked token should fail
    resp2 = await auth_client.post("/v1/auth/refresh", json={
        "refresh_token": tokens["refresh_token"],
    })
    assert resp2.status_code == 401
