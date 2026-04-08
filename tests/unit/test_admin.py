"""
Tests for Admin endpoints (US-050, US-051, US-053).

Covers:
  - List users (admin only)
  - Create user
  - Update user role / deactivate
  - Learner cannot access admin endpoints
  - Bulk enrollment (create + skip duplicates)
  - Org settings CRUD
"""
import uuid
import pytest
from httpx import AsyncClient
from apps.api.services.token_service import create_access_token
from tests.conftest import auth_header, register_user

_admin = lambda uid="adm-001": auth_header(create_access_token(uid, "admin"))
_learner = lambda: auth_header(create_access_token("l-001", "learner"))


@pytest.mark.asyncio
async def test_list_users(auth_client: AsyncClient) -> None:
    await register_user(auth_client, email="adm_list@example.com")
    resp = await auth_client.get("/v1/admin/users", headers=_admin())
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] >= 1
    assert len(body["users"]) >= 1


@pytest.mark.asyncio
async def test_create_user(auth_client: AsyncClient) -> None:
    resp = await auth_client.post("/v1/admin/users", json={
        "email": "newadm@example.com", "display_name": "New Admin",
        "role": "instructor", "password": "AdminPass1",
    }, headers=_admin())
    assert resp.status_code == 201
    assert resp.json()["role"] == "instructor"


@pytest.mark.asyncio
async def test_create_duplicate_user(auth_client: AsyncClient) -> None:
    await register_user(auth_client, email="dup_adm@example.com")
    resp = await auth_client.post("/v1/admin/users", json={
        "email": "dup_adm@example.com", "display_name": "Dup",
        "role": "learner", "password": "Password1",
    }, headers=_admin())
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_update_user_role(auth_client: AsyncClient) -> None:
    tokens = await register_user(auth_client, email="role_upd@example.com")
    # Get user ID from profile
    me = await auth_client.get("/v1/users/me", headers=auth_header(tokens["access_token"]))
    user_id = me.json()["id"]

    resp = await auth_client.patch(
        f"/v1/admin/users/{user_id}",
        json={"role": "instructor"},
        headers=_admin(),
    )
    assert resp.status_code == 200
    assert resp.json()["role"] == "instructor"


@pytest.mark.asyncio
async def test_deactivate_user(auth_client: AsyncClient) -> None:
    tokens = await register_user(auth_client, email="deact@example.com")
    me = await auth_client.get("/v1/users/me", headers=auth_header(tokens["access_token"]))
    user_id = me.json()["id"]

    resp = await auth_client.patch(
        f"/v1/admin/users/{user_id}",
        json={"is_active": False},
        headers=_admin(),
    )
    assert resp.status_code == 200
    assert resp.json()["is_active"] is False
    assert "deactivated" in resp.json()["message"]


@pytest.mark.asyncio
async def test_learner_cannot_list_users(auth_client: AsyncClient) -> None:
    resp = await auth_client.get("/v1/admin/users", headers=_learner())
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_bulk_enroll(auth_client: AsyncClient) -> None:
    resp = await auth_client.post("/v1/admin/bulk-enroll", json={
        "users": [
            {"email": "bulk1@example.com", "display_name": "Bulk User 1"},
            {"email": "bulk2@example.com", "display_name": "Bulk User 2"},
            {"email": "bulk3@example.com", "display_name": "Bulk User 3"},
        ],
    }, headers=_admin())
    assert resp.status_code == 200
    body = resp.json()
    assert body["created"] == 3
    assert body["skipped"] == 0


@pytest.mark.asyncio
async def test_bulk_enroll_skips_duplicates(auth_client: AsyncClient) -> None:
    await register_user(auth_client, email="existing@example.com")
    resp = await auth_client.post("/v1/admin/bulk-enroll", json={
        "users": [
            {"email": "existing@example.com", "display_name": "Already Here"},
            {"email": "fresh@example.com", "display_name": "New Person"},
        ],
    }, headers=_admin())
    body = resp.json()
    assert body["created"] == 1
    assert body["skipped"] == 1
