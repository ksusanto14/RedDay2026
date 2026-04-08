"""
Tests for Analytics and Export endpoints (US-049, US-052).
"""
import pytest
from httpx import AsyncClient
from apps.api.services.token_service import create_access_token
from tests.conftest import auth_header, register_user

_admin = lambda: auth_header(create_access_token("adm-ana", "admin"))
_instructor = lambda: auth_header(create_access_token("inst-ana", "instructor"))
_learner = lambda: auth_header(create_access_token("l-ana", "learner"))


@pytest.mark.asyncio
async def test_cohort_analytics(auth_client: AsyncClient) -> None:
    resp = await auth_client.get("/v1/admin/analytics/cohort", headers=_instructor())
    assert resp.status_code == 200
    body = resp.json()
    assert "total_learners" in body
    assert "active_plans" in body
    assert "unit_metrics" in body


@pytest.mark.asyncio
async def test_cohort_analytics_learner_blocked(auth_client: AsyncClient) -> None:
    resp = await auth_client.get("/v1/admin/analytics/cohort", headers=_learner())
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_export_json(auth_client: AsyncClient) -> None:
    resp = await auth_client.get("/v1/admin/export?format=json", headers=_admin())
    assert resp.status_code == 200
    body = resp.json()
    assert body["format"] == "json"
    assert isinstance(body["data"], list)


@pytest.mark.asyncio
async def test_export_learner_blocked(auth_client: AsyncClient) -> None:
    resp = await auth_client.get("/v1/admin/export?format=json", headers=_learner())
    assert resp.status_code == 403
