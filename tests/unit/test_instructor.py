"""
Tests for Instructor Portal (US-045, US-046, US-047, US-048).

Covers:
  - Syllabus upload extracts topics
  - Review queue returns pending items
  - Approve/reject/edit review items
  - Unit lock/unlock
  - Learner role cannot access instructor endpoints
"""
import uuid
import pytest
from httpx import AsyncClient
from apps.api.services.token_service import create_access_token
from tests.conftest import auth_header, register_user

SAMPLE_PROFILE = {
    "goals": [{"domain": "software_engineering", "target_role": "SWE"}],
    "weekly_availability_hours": 10.0,
    "preferred_formats": ["text"],
    "competency_nodes": {},
}


def _instructor_token(user_id: str = "inst-001") -> str:
    """Create a token with instructor role."""
    return create_access_token(user_id, "instructor")


def _admin_token(user_id: str = "admin-001") -> str:
    return create_access_token(user_id, "admin")


def _learner_token(user_id: str = "learner-001") -> str:
    return create_access_token(user_id, "learner")


# ── Syllabus Upload ──────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_syllabus_upload(auth_client: AsyncClient) -> None:
    resp = await auth_client.post("/v1/instructors/syllabi", json={
        "title": "Intro to Python",
        "content": (
            "1. Variables and Data Types\n"
            "2. Control Flow\n"
            "3. Functions\n"
            "4. Object-Oriented Programming\n"
            "5. Error Handling\n"
        ),
        "domain": "software_engineering",
    }, headers=auth_header(_instructor_token()))

    assert resp.status_code == 201
    body = resp.json()
    assert len(body["topics_extracted"]) >= 4
    assert body["syllabus_id"]


@pytest.mark.asyncio
async def test_syllabus_upload_bullet_points(auth_client: AsyncClient) -> None:
    resp = await auth_client.post("/v1/instructors/syllabi", json={
        "title": "Data Science Course",
        "content": (
            "- Statistics Fundamentals\n"
            "- Linear Regression\n"
            "- Classification Models\n"
            "* Neural Networks\n"
        ),
        "domain": "data_science",
    }, headers=auth_header(_instructor_token()))

    assert resp.status_code == 201
    assert len(resp.json()["topics_extracted"]) >= 3


@pytest.mark.asyncio
async def test_learner_cannot_upload_syllabus(auth_client: AsyncClient) -> None:
    resp = await auth_client.post("/v1/instructors/syllabi", json={
        "title": "Test", "content": "Some content here for testing.",
    }, headers=auth_header(_learner_token()))
    assert resp.status_code == 403


# ── Review Queue ──────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_review_queue_returns_items(auth_client: AsyncClient) -> None:
    # Setup: create a learner with a lesson (generates pending content)
    tokens = await register_user(auth_client, email="inst_rq@example.com")
    h = auth_header(tokens["access_token"])
    await auth_client.post("/v1/profile", json=SAMPLE_PROFILE, headers=h)
    plan_resp = await auth_client.post("/v1/curriculum/generate",
                                        json={"domain": "software_engineering"}, headers=h)
    unit_id = plan_resp.json()["units"][0]["id"]
    await auth_client.get(f"/v1/lessons/{unit_id}?format=explain", headers=h)

    # Now check instructor's review queue
    resp = await auth_client.get(
        "/v1/instructors/inst-001/review-queue",
        headers=auth_header(_instructor_token()),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] >= 1
    assert body["items"][0]["status"] == "pending"


@pytest.mark.asyncio
async def test_approve_review_item(auth_client: AsyncClient) -> None:
    # Setup lesson content
    tokens = await register_user(auth_client, email="inst_appr@example.com")
    h = auth_header(tokens["access_token"])
    await auth_client.post("/v1/profile", json=SAMPLE_PROFILE, headers=h)
    plan_resp = await auth_client.post("/v1/curriculum/generate",
                                        json={"domain": "software_engineering"}, headers=h)
    unit_id = plan_resp.json()["units"][0]["id"]
    lesson_resp = await auth_client.get(f"/v1/lessons/{unit_id}?format=explain", headers=h)
    content_id = lesson_resp.json()["content_id"]

    # Approve
    resp = await auth_client.patch(
        f"/v1/instructors/review/{content_id}",
        json={"action": "approve"},
        headers=auth_header(_instructor_token()),
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "approved"


@pytest.mark.asyncio
async def test_reject_review_item(auth_client: AsyncClient) -> None:
    tokens = await register_user(auth_client, email="inst_rej@example.com")
    h = auth_header(tokens["access_token"])
    await auth_client.post("/v1/profile", json=SAMPLE_PROFILE, headers=h)
    plan_resp = await auth_client.post("/v1/curriculum/generate",
                                        json={"domain": "software_engineering"}, headers=h)
    unit_id = plan_resp.json()["units"][0]["id"]
    lesson_resp = await auth_client.get(f"/v1/lessons/{unit_id}?format=explain", headers=h)
    content_id = lesson_resp.json()["content_id"]

    resp = await auth_client.patch(
        f"/v1/instructors/review/{content_id}",
        json={"action": "reject"},
        headers=auth_header(_instructor_token()),
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "rejected"


# ── Unit Lock ─────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_lock_unit(auth_client: AsyncClient) -> None:
    tokens = await register_user(auth_client, email="inst_lock@example.com")
    h = auth_header(tokens["access_token"])
    await auth_client.post("/v1/profile", json=SAMPLE_PROFILE, headers=h)
    plan_resp = await auth_client.post("/v1/curriculum/generate",
                                        json={"domain": "software_engineering"}, headers=h)
    unit_id = plan_resp.json()["units"][0]["id"]

    resp = await auth_client.patch(
        f"/v1/instructors/units/{unit_id}/lock",
        json={"instructor_locked": True},
        headers=auth_header(_instructor_token()),
    )
    assert resp.status_code == 200
    assert resp.json()["instructor_locked"] is True


@pytest.mark.asyncio
async def test_unlock_unit(auth_client: AsyncClient) -> None:
    tokens = await register_user(auth_client, email="inst_unlock@example.com")
    h = auth_header(tokens["access_token"])
    await auth_client.post("/v1/profile", json=SAMPLE_PROFILE, headers=h)
    plan_resp = await auth_client.post("/v1/curriculum/generate",
                                        json={"domain": "software_engineering"}, headers=h)
    unit_id = plan_resp.json()["units"][0]["id"]

    # Lock then unlock
    await auth_client.patch(f"/v1/instructors/units/{unit_id}/lock",
                            json={"instructor_locked": True},
                            headers=auth_header(_instructor_token()))
    resp = await auth_client.patch(
        f"/v1/instructors/units/{unit_id}/lock",
        json={"instructor_locked": False},
        headers=auth_header(_instructor_token()),
    )
    assert resp.json()["instructor_locked"] is False
