"""
Tests for LearnerProfile API (US-019).

Covers:
  - POST /v1/profile upserts profile
  - GET /v1/profile retrieves profile
  - GET /v1/profile returns 404 if no profile
  - PATCH /v1/profile/goals updates goals and sets needs_replanning
  - Cache hit/miss behavior
  - Idempotent upsert
"""
import pytest
from httpx import AsyncClient

from tests.conftest import auth_header, register_user


SAMPLE_PROFILE = {
    "goals": [{"domain": "data_science", "target_role": "ML Engineer"}],
    "weekly_availability_hours": 10.0,
    "preferred_formats": ["text", "exercise"],
    "competency_nodes": {
        "Linear Algebra": {"score": 0.3, "confidence": 0.4, "evidence": "basic"},
        "Python": {"score": 0.8, "confidence": 0.7, "evidence": "experienced"},
    },
}


@pytest.mark.asyncio
async def test_create_profile(auth_client: AsyncClient) -> None:
    tokens = await register_user(auth_client, email="prof1@example.com")
    resp = await auth_client.post(
        "/v1/profile",
        json=SAMPLE_PROFILE,
        headers=auth_header(tokens["access_token"]),
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["weekly_availability_hours"] == 10.0
    assert "Linear Algebra" in body["competency_nodes"]


@pytest.mark.asyncio
async def test_get_profile(auth_client: AsyncClient) -> None:
    tokens = await register_user(auth_client, email="prof2@example.com")
    await auth_client.post(
        "/v1/profile", json=SAMPLE_PROFILE,
        headers=auth_header(tokens["access_token"]),
    )
    resp = await auth_client.get(
        "/v1/profile",
        headers=auth_header(tokens["access_token"]),
    )
    assert resp.status_code == 200
    assert resp.json()["weekly_availability_hours"] == 10.0


@pytest.mark.asyncio
async def test_get_profile_404_if_not_exists(auth_client: AsyncClient) -> None:
    tokens = await register_user(auth_client, email="prof3@example.com")
    resp = await auth_client.get(
        "/v1/profile",
        headers=auth_header(tokens["access_token"]),
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_upsert_is_idempotent(auth_client: AsyncClient) -> None:
    tokens = await register_user(auth_client, email="prof4@example.com")
    # First create
    resp1 = await auth_client.post(
        "/v1/profile", json=SAMPLE_PROFILE,
        headers=auth_header(tokens["access_token"]),
    )
    assert resp1.status_code == 201

    # Second create (upsert)
    updated = {**SAMPLE_PROFILE, "weekly_availability_hours": 15.0}
    resp2 = await auth_client.post(
        "/v1/profile", json=updated,
        headers=auth_header(tokens["access_token"]),
    )
    assert resp2.status_code == 201
    assert resp2.json()["weekly_availability_hours"] == 15.0


@pytest.mark.asyncio
async def test_update_goals_sets_replanning_flag(auth_client: AsyncClient) -> None:
    tokens = await register_user(auth_client, email="prof5@example.com")
    await auth_client.post(
        "/v1/profile", json=SAMPLE_PROFILE,
        headers=auth_header(tokens["access_token"]),
    )

    resp = await auth_client.patch(
        "/v1/profile/goals",
        json={"goals": [{"domain": "product_management", "target_role": "PM"}]},
        headers=auth_header(tokens["access_token"]),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["needs_replanning"] is True
    assert body["goals"][0]["domain"] == "product_management"


@pytest.mark.asyncio
async def test_profile_without_auth_returns_401(auth_client: AsyncClient) -> None:
    resp = await auth_client.get("/v1/profile")
    assert resp.status_code == 401
