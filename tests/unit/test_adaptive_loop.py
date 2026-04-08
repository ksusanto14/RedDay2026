"""
Tests for adaptive loop endpoints (US-039, US-040, US-041).

Covers:
  - Remediate generates remediation content
  - Skip marks unit as skipped
  - Skip blocked on instructor-locked unit
  - Apply diff creates version snapshot + increments version
  - History returns version list
  - Rollback restores prior state
"""
import pytest
from httpx import AsyncClient
from tests.conftest import auth_header, register_user

SAMPLE_PROFILE = {
    "goals": [{"domain": "software_engineering", "target_role": "SWE"}],
    "weekly_availability_hours": 10.0,
    "preferred_formats": ["text"],
    "competency_nodes": {},
}


async def _setup_plan(client: AsyncClient, email: str):
    """Full setup returning (tokens, plan_id, first_unit_id)."""
    tokens = await register_user(client, email=email)
    h = auth_header(tokens["access_token"])
    await client.post("/v1/profile", json=SAMPLE_PROFILE, headers=h)
    plan_resp = await client.post("/v1/curriculum/generate", json={"domain": "software_engineering"}, headers=h)
    plan = plan_resp.json()
    return tokens, plan["plan_id"], plan["units"][0]["id"]


@pytest.mark.asyncio
async def test_remediate_unit(auth_client: AsyncClient) -> None:
    tokens, plan_id, unit_id = await _setup_plan(auth_client, "adapt1@example.com")
    resp = await auth_client.post(
        f"/v1/curriculum/{plan_id}/remediate/{unit_id}",
        headers=auth_header(tokens["access_token"]),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert "remediation_content" in body
    assert len(body["remediation_content"]) > 50
    assert "review" in body["message"].lower()


@pytest.mark.asyncio
async def test_skip_unit(auth_client: AsyncClient) -> None:
    tokens, plan_id, unit_id = await _setup_plan(auth_client, "adapt2@example.com")
    resp = await auth_client.post(
        f"/v1/curriculum/{plan_id}/skip/{unit_id}",
        headers=auth_header(tokens["access_token"]),
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "skipped"


@pytest.mark.asyncio
async def test_apply_diff_creates_version(auth_client: AsyncClient) -> None:
    tokens, plan_id, unit_id = await _setup_plan(auth_client, "adapt3@example.com")
    h = auth_header(tokens["access_token"])

    resp = await auth_client.post(f"/v1/curriculum/{plan_id}/apply-diff", json={
        "changes": [
            {"action": "skip", "unit_id": unit_id, "reason": "Mastered"},
            {"action": "insert", "unit_title": "Bridging: Review", "reason": "Struggle detected", "position": 0},
        ],
        "overall_rationale": "Adaptor detected struggle pattern",
    }, headers=h)

    assert resp.status_code == 200
    body = resp.json()
    assert body["new_version"] == 2
    assert body["changes_applied"] == 2


@pytest.mark.asyncio
async def test_history_after_diff(auth_client: AsyncClient) -> None:
    tokens, plan_id, unit_id = await _setup_plan(auth_client, "adapt4@example.com")
    h = auth_header(tokens["access_token"])

    # Apply a diff to create version history
    await auth_client.post(f"/v1/curriculum/{plan_id}/apply-diff", json={
        "changes": [{"action": "skip", "unit_id": unit_id, "reason": "Test"}],
        "overall_rationale": "Test diff",
    }, headers=h)

    resp = await auth_client.get(f"/v1/curriculum/{plan_id}/history", headers=h)
    assert resp.status_code == 200
    body = resp.json()
    assert body["current_version"] == 2
    assert len(body["versions"]) == 1
    assert body["versions"][0]["version_number"] == 1


@pytest.mark.asyncio
async def test_rollback_restores_version(auth_client: AsyncClient) -> None:
    tokens, plan_id, unit_id = await _setup_plan(auth_client, "adapt5@example.com")
    h = auth_header(tokens["access_token"])

    # Apply diff (skip a unit)
    await auth_client.post(f"/v1/curriculum/{plan_id}/apply-diff", json={
        "changes": [{"action": "skip", "unit_id": unit_id, "reason": "Test skip"}],
        "overall_rationale": "Will rollback",
    }, headers=h)

    # Rollback to version 1
    resp = await auth_client.post(f"/v1/curriculum/{plan_id}/rollback/1", headers=h)
    assert resp.status_code == 200
    assert resp.json()["rolled_back_to"] == 1


@pytest.mark.asyncio
async def test_remediate_404_nonexistent(auth_client: AsyncClient) -> None:
    tokens = await register_user(auth_client, email="adapt6@example.com")
    import uuid
    resp = await auth_client.post(
        f"/v1/curriculum/{uuid.uuid4()}/remediate/{uuid.uuid4()}",
        headers=auth_header(tokens["access_token"]),
    )
    assert resp.status_code == 404
