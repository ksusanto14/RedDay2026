"""
Tests for the /health endpoint (US-005).

Sprint 1 acceptance criteria:
  - GET /health returns 200 with status, version, environment, services
  - Response follows documented JSON schema
"""
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_returns_200(client: AsyncClient) -> None:
    """Health endpoint returns 200 with all expected fields."""
    response = await client.get("/health")
    assert response.status_code == 200

    body = response.json()
    assert "status" in body
    assert "version" in body
    assert "environment" in body
    assert "services" in body


@pytest.mark.asyncio
async def test_health_version_matches_config(client: AsyncClient) -> None:
    """Health endpoint reports the version from settings."""
    response = await client.get("/health")
    body = response.json()
    assert body["version"] == "0.1.0"
    assert body["environment"] == "development"


@pytest.mark.asyncio
async def test_health_reports_redis_status(client: AsyncClient) -> None:
    """Health endpoint checks Redis connectivity."""
    response = await client.get("/health")
    body = response.json()
    assert "redis" in body["services"]
    # fakeredis responds to ping, so status should be ok
    assert body["services"]["redis"]["status"] == "ok"


@pytest.mark.asyncio
async def test_health_reports_db_status(client: AsyncClient) -> None:
    """Health endpoint checks database connectivity."""
    response = await client.get("/health")
    body = response.json()
    # DB engine is not initialized in test (no init_engine called), so it should show not_initialized
    assert "database" in body["services"]


@pytest.mark.asyncio
async def test_health_has_trace_id_header(client: AsyncClient) -> None:
    """Every response should include X-Trace-Id header from logging middleware."""
    response = await client.get("/health")
    assert "x-trace-id" in response.headers


@pytest.mark.asyncio
async def test_nonexistent_route_returns_404(client: AsyncClient) -> None:
    """Unknown routes return 404, not 500."""
    response = await client.get("/v1/does-not-exist")
    assert response.status_code == 404
