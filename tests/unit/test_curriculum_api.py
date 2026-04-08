"""
Tests for Curriculum API (US-023, US-026).

Covers:
  - POST /v1/curriculum/generate creates a plan
  - GET /v1/curriculum/{plan_id} retrieves plan with units
  - POST approve transitions draft → active
  - POST reject transitions draft → archived
  - Cannot approve non-draft plans
  - Schedule endpoint returns weekly breakdown
"""
import json
import pytest
from httpx import AsyncClient

from tests.conftest import auth_header, register_user


SAMPLE_PROFILE = {
    "goals": [{"domain": "software_engineering", "target_role": "SWE"}],
    "weekly_availability_hours": 10.0,
    "preferred_formats": ["text", "exercise"],
    "competency_nodes": {
        "Variables and Data Types": {"score": 0.9, "confidence": 0.8, "evidence": "strong"},
        "Control Flow (if/else/loops)": {"score": 0.9, "confidence": 0.8, "evidence": "strong"},
    },
}


async def _setup_with_plan(client: AsyncClient, email: str = "curr@example.com"):
    """Register user, create profile, generate plan. Returns (tokens, plan_response)."""
    tokens = await register_user(client, email=email)
    headers = auth_header(tokens["access_token"])

    await client.post("/v1/profile", json=SAMPLE_PROFILE, headers=headers)

    plan_resp = await client.post(
        "/v1/curriculum/generate",
        json={"domain": "software_engineering"},
        headers=headers,
    )
    return tokens, plan_resp


@pytest.mark.asyncio
async def test_generate_plan(auth_client: AsyncClient) -> None:
    tokens, resp = await _setup_with_plan(auth_client, email="gen1@example.com")
    assert resp.status_code == 201
    body = resp.json()
    assert body["status"] == "draft"
    assert body["total_units"] > 0
    assert len(body["units"]) > 0


@pytest.mark.asyncio
async def test_get_plan(auth_client: AsyncClient) -> None:
    tokens, create_resp = await _setup_with_plan(auth_client, email="get1@example.com")
    plan_id = create_resp.json()["plan_id"]

    resp = await auth_client.get(
        f"/v1/curriculum/{plan_id}",
        headers=auth_header(tokens["access_token"]),
    )
    assert resp.status_code == 200
    assert resp.json()["plan_id"] == plan_id
    assert len(resp.json()["units"]) > 0


@pytest.mark.asyncio
async def test_approve_plan(auth_client: AsyncClient) -> None:
    tokens, create_resp = await _setup_with_plan(auth_client, email="appr1@example.com")
    plan_id = create_resp.json()["plan_id"]

    resp = await auth_client.post(
        f"/v1/curriculum/{plan_id}/approve",
        headers=auth_header(tokens["access_token"]),
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "active"

    # Verify persisted
    get_resp = await auth_client.get(
        f"/v1/curriculum/{plan_id}",
        headers=auth_header(tokens["access_token"]),
    )
    assert get_resp.json()["status"] == "active"


@pytest.mark.asyncio
async def test_reject_plan(auth_client: AsyncClient) -> None:
    tokens, create_resp = await _setup_with_plan(auth_client, email="rej1@example.com")
    plan_id = create_resp.json()["plan_id"]

    resp = await auth_client.post(
        f"/v1/curriculum/{plan_id}/reject",
        headers=auth_header(tokens["access_token"]),
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "archived"


@pytest.mark.asyncio
async def test_cannot_approve_active_plan(auth_client: AsyncClient) -> None:
    tokens, create_resp = await _setup_with_plan(auth_client, email="dbl1@example.com")
    plan_id = create_resp.json()["plan_id"]

    # Approve once
    await auth_client.post(
        f"/v1/curriculum/{plan_id}/approve",
        headers=auth_header(tokens["access_token"]),
    )
    # Try to approve again
    resp = await auth_client.post(
        f"/v1/curriculum/{plan_id}/approve",
        headers=auth_header(tokens["access_token"]),
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_get_schedule(auth_client: AsyncClient) -> None:
    tokens, create_resp = await _setup_with_plan(auth_client, email="sched1@example.com")
    plan_id = create_resp.json()["plan_id"]

    resp = await auth_client.get(
        f"/v1/curriculum/{plan_id}/schedule",
        headers=auth_header(tokens["access_token"]),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["weeks"]) > 0
    assert body["weeks"][0]["week"] == 1


@pytest.mark.asyncio
async def test_generate_without_profile_returns_404(auth_client: AsyncClient) -> None:
    tokens = await register_user(auth_client, email="noprof@example.com")
    resp = await auth_client.post(
        "/v1/curriculum/generate",
        json={"domain": "software_engineering"},
        headers=auth_header(tokens["access_token"]),
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_plan_skips_mastered_topics(auth_client: AsyncClient) -> None:
    tokens, resp = await _setup_with_plan(auth_client, email="skip1@example.com")
    body = resp.json()
    titles = [u["title"] for u in body["units"]]
    # These were scored 0.9 in the profile
    assert "Variables and Data Types" not in titles
    assert "Control Flow (if/else/loops)" not in titles
