"""
Tests for user profile endpoints (US-011).

Covers:
  - GET /v1/users/me returns user profile
  - PATCH /v1/users/me updates display name
  - Profile reflects correct data after update
"""
import pytest
from httpx import AsyncClient

from tests.conftest import auth_header, register_user


@pytest.mark.asyncio
async def test_get_me_returns_profile(auth_client: AsyncClient) -> None:
    tokens = await register_user(
        auth_client,
        email="profile@example.com",
        display_name="Profile User",
    )
    resp = await auth_client.get(
        "/v1/users/me",
        headers=auth_header(tokens["access_token"]),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["email"] == "profile@example.com"
    assert body["display_name"] == "Profile User"
    assert body["role"] == "learner"
    assert "id" in body
    assert "created_at" in body


@pytest.mark.asyncio
async def test_update_display_name(auth_client: AsyncClient) -> None:
    tokens = await register_user(
        auth_client,
        email="rename@example.com",
        display_name="Old Name",
    )
    resp = await auth_client.patch(
        "/v1/users/me",
        json={"display_name": "New Name"},
        headers=auth_header(tokens["access_token"]),
    )
    assert resp.status_code == 200
    assert resp.json()["display_name"] == "New Name"


@pytest.mark.asyncio
async def test_update_preserves_other_fields(auth_client: AsyncClient) -> None:
    tokens = await register_user(
        auth_client,
        email="preserve@example.com",
        display_name="Keep Me",
    )
    # Update display name
    await auth_client.patch(
        "/v1/users/me",
        json={"display_name": "Changed"},
        headers=auth_header(tokens["access_token"]),
    )
    # Verify email is unchanged
    resp = await auth_client.get(
        "/v1/users/me",
        headers=auth_header(tokens["access_token"]),
    )
    body = resp.json()
    assert body["email"] == "preserve@example.com"
    assert body["display_name"] == "Changed"
    assert body["role"] == "learner"


@pytest.mark.asyncio
async def test_empty_update_is_noop(auth_client: AsyncClient) -> None:
    tokens = await register_user(
        auth_client,
        email="noop@example.com",
        display_name="No Change",
    )
    resp = await auth_client.patch(
        "/v1/users/me",
        json={},
        headers=auth_header(tokens["access_token"]),
    )
    assert resp.status_code == 200
    assert resp.json()["display_name"] == "No Change"


@pytest.mark.asyncio
async def test_get_me_without_auth_returns_401(auth_client: AsyncClient) -> None:
    resp = await auth_client.get("/v1/users/me")
    assert resp.status_code == 401
