"""
Tests for Assessments API (US-034, US-037).

Covers:
  - Submit quiz answers and receive score
  - Perfect score returns NEXT_UNIT
  - Failing score returns REMEDIATION
  - Assessment result persisted and retrievable
  - 404 for nonexistent content
"""
import json
import uuid
import pytest
from httpx import AsyncClient

from tests.conftest import auth_header, register_user


SAMPLE_PROFILE = {
    "goals": [{"domain": "software_engineering", "target_role": "SWE"}],
    "weekly_availability_hours": 10.0,
    "preferred_formats": ["text"],
    "competency_nodes": {},
}


async def _setup_with_lesson(client: AsyncClient, email: str):
    """Full setup: register → profile → plan → lesson. Returns (tokens, unit_id, content_id, quiz)."""
    tokens = await register_user(client, email=email)
    headers = auth_header(tokens["access_token"])

    await client.post("/v1/profile", json=SAMPLE_PROFILE, headers=headers)

    plan_resp = await client.post(
        "/v1/curriculum/generate", json={"domain": "software_engineering"}, headers=headers,
    )
    unit_id = plan_resp.json()["units"][0]["id"]

    lesson_resp = await client.get(f"/v1/lessons/{unit_id}?format=explain", headers=headers)
    lesson = lesson_resp.json()
    return tokens, unit_id, lesson["content_id"], lesson["quiz"]


@pytest.mark.asyncio
async def test_submit_perfect_score(auth_client: AsyncClient) -> None:
    tokens, unit_id, content_id, quiz = await _setup_with_lesson(auth_client, "quiz1@example.com")

    # Answer all questions correctly
    answers = [
        {"question_id": q["id"], "selected_answer": q["correct_answer"]}
        for q in quiz["questions"]
    ]

    resp = await auth_client.post("/v1/assessments", json={
        "content_id": content_id, "unit_id": unit_id,
        "answers": answers, "time_spent_seconds": 120,
    }, headers=auth_header(tokens["access_token"]))

    assert resp.status_code == 200
    body = resp.json()
    assert body["score"] == 1.0
    assert body["passed"] is True
    assert body["next_action"]["type"] == "NEXT_UNIT"
    assert "Perfect" in body["feedback"] or "100%" in body["feedback"]


@pytest.mark.asyncio
async def test_submit_failing_score(auth_client: AsyncClient) -> None:
    tokens, unit_id, content_id, quiz = await _setup_with_lesson(auth_client, "quiz2@example.com")

    # Answer all questions wrong
    answers = [
        {"question_id": q["id"], "selected_answer": "wrong answer"}
        for q in quiz["questions"]
    ]

    resp = await auth_client.post("/v1/assessments", json={
        "content_id": content_id, "unit_id": unit_id,
        "answers": answers, "time_spent_seconds": 60,
    }, headers=auth_header(tokens["access_token"]))

    body = resp.json()
    assert body["score"] == 0.0
    assert body["passed"] is False
    assert body["next_action"]["type"] == "REMEDIATION"


@pytest.mark.asyncio
async def test_partial_score(auth_client: AsyncClient) -> None:
    tokens, unit_id, content_id, quiz = await _setup_with_lesson(auth_client, "quiz3@example.com")

    # Answer first correct, rest wrong
    answers = [
        {"question_id": quiz["questions"][0]["id"],
         "selected_answer": quiz["questions"][0]["correct_answer"]},
    ] + [
        {"question_id": q["id"], "selected_answer": "nope"}
        for q in quiz["questions"][1:]
    ]

    resp = await auth_client.post("/v1/assessments", json={
        "content_id": content_id, "unit_id": unit_id,
        "answers": answers, "time_spent_seconds": 90,
    }, headers=auth_header(tokens["access_token"]))

    body = resp.json()
    assert 0.0 < body["score"] < 1.0


@pytest.mark.asyncio
async def test_get_assessment_result(auth_client: AsyncClient) -> None:
    tokens, unit_id, content_id, quiz = await _setup_with_lesson(auth_client, "quiz4@example.com")

    answers = [
        {"question_id": q["id"], "selected_answer": q["correct_answer"]}
        for q in quiz["questions"]
    ]

    submit_resp = await auth_client.post("/v1/assessments", json={
        "content_id": content_id, "unit_id": unit_id, "answers": answers,
        "time_spent_seconds": 100,
    }, headers=auth_header(tokens["access_token"]))

    assessment_id = submit_resp.json()["assessment_id"]

    resp = await auth_client.get(
        f"/v1/assessments/{assessment_id}",
        headers=auth_header(tokens["access_token"]),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["score"] == 1.0
    assert body["attempt_number"] == 1
    assert body["time_spent_seconds"] == 100


@pytest.mark.asyncio
async def test_404_for_nonexistent_content(auth_client: AsyncClient) -> None:
    tokens = await register_user(auth_client, email="quiz5@example.com")
    resp = await auth_client.post("/v1/assessments", json={
        "content_id": str(uuid.uuid4()), "unit_id": str(uuid.uuid4()),
        "answers": [], "time_spent_seconds": 0,
    }, headers=auth_header(tokens["access_token"]))
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_assessment_without_auth(auth_client: AsyncClient) -> None:
    resp = await auth_client.post("/v1/assessments", json={
        "content_id": str(uuid.uuid4()), "unit_id": str(uuid.uuid4()),
        "answers": [], "time_spent_seconds": 0,
    })
    assert resp.status_code == 401
