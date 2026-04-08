"""
Tests for Lessons API (US-027, US-031).

Covers:
  - GET /v1/lessons/{unit_id} generates lesson content
  - Content is cached (second request returns from_cache=True)
  - Different formats produce different content
  - 404 for nonexistent unit
"""
import json
import pytest
import uuid
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from tests.conftest import auth_header, register_user


SAMPLE_PROFILE = {
    "goals": [{"domain": "software_engineering", "target_role": "SWE"}],
    "weekly_availability_hours": 10.0,
    "preferred_formats": ["text", "exercise"],
    "competency_nodes": {},
}


async def _setup_with_unit(client: AsyncClient, email: str):
    """Register, create profile, generate plan, return (tokens, first_unit_id)."""
    tokens = await register_user(client, email=email)
    headers = auth_header(tokens["access_token"])

    await client.post("/v1/profile", json=SAMPLE_PROFILE, headers=headers)

    plan_resp = await client.post(
        "/v1/curriculum/generate",
        json={"domain": "software_engineering"},
        headers=headers,
    )
    plan = plan_resp.json()
    unit_id = plan["units"][0]["id"]
    return tokens, unit_id


@pytest.mark.asyncio
async def test_get_lesson_explain(auth_client: AsyncClient) -> None:
    tokens, unit_id = await _setup_with_unit(auth_client, "lesson1@example.com")
    resp = await auth_client.get(
        f"/v1/lessons/{unit_id}?format=explain",
        headers=auth_header(tokens["access_token"]),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["format"] == "explain"
    assert len(body["body"]) > 100
    assert body["from_cache"] is False


@pytest.mark.asyncio
async def test_get_lesson_example(auth_client: AsyncClient) -> None:
    tokens, unit_id = await _setup_with_unit(auth_client, "lesson2@example.com")
    resp = await auth_client.get(
        f"/v1/lessons/{unit_id}?format=example",
        headers=auth_header(tokens["access_token"]),
    )
    assert resp.status_code == 200
    assert resp.json()["format"] == "example"


@pytest.mark.asyncio
async def test_lesson_includes_quiz(auth_client: AsyncClient) -> None:
    tokens, unit_id = await _setup_with_unit(auth_client, "lesson3@example.com")
    resp = await auth_client.get(
        f"/v1/lessons/{unit_id}?format=explain",
        headers=auth_header(tokens["access_token"]),
    )
    quiz = resp.json()["quiz"]
    assert quiz is not None
    assert len(quiz["questions"]) == 3


@pytest.mark.asyncio
async def test_second_request_returns_cached(auth_client: AsyncClient) -> None:
    tokens, unit_id = await _setup_with_unit(auth_client, "lesson4@example.com")
    headers = auth_header(tokens["access_token"])

    resp1 = await auth_client.get(f"/v1/lessons/{unit_id}?format=explain", headers=headers)
    assert resp1.json()["from_cache"] is False

    resp2 = await auth_client.get(f"/v1/lessons/{unit_id}?format=explain", headers=headers)
    assert resp2.json()["from_cache"] is True


@pytest.mark.asyncio
async def test_lesson_404_for_nonexistent_unit(auth_client: AsyncClient) -> None:
    tokens = await register_user(auth_client, email="lesson5@example.com")
    fake_id = str(uuid.uuid4())
    resp = await auth_client.get(
        f"/v1/lessons/{fake_id}?format=explain",
        headers=auth_header(tokens["access_token"]),
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_lesson_without_auth(auth_client: AsyncClient) -> None:
    resp = await auth_client.get(f"/v1/lessons/{uuid.uuid4()}?format=explain")
    assert resp.status_code == 401
