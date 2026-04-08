"""
Admin router (US-050, US-051, US-053).

Endpoints:
  GET    /v1/admin/users                       — list users (paginated)
  POST   /v1/admin/users                       — create user
  PATCH  /v1/admin/users/{userId}              — update role / deactivate
  GET    /v1/admin/orgs/{orgId}/settings       — get org settings
  PATCH  /v1/admin/orgs/{orgId}/settings       — update org settings
  POST   /v1/admin/bulk-enroll                 — bulk enroll from CSV-like payload
"""
import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.middleware.auth import CurrentUser, require_role
from apps.api.services.auth_service import hash_password
from packages.db.models.user import Organization, User
from packages.db.session import get_db
from packages.shared.logging import get_logger

log = get_logger(__name__)
router = APIRouter(prefix="/v1/admin", tags=["admin"])


# ── Schemas ───────────────────────────────────────────────────────────────────

class UserListItem(BaseModel):
    id: str
    email: str
    display_name: str
    role: str
    is_active: bool


class UserListResponse(BaseModel):
    users: list[UserListItem]
    total: int
    page: int
    page_size: int


class CreateUserRequest(BaseModel):
    email: str = Field(..., max_length=320)
    display_name: str = Field(..., max_length=255)
    role: str = Field("learner", pattern="^(learner|instructor|admin)$")
    password: str = Field(..., min_length=8)


class UpdateUserRequest(BaseModel):
    role: str | None = Field(None, pattern="^(learner|instructor|admin)$")
    is_active: bool | None = None


class UserResponse(BaseModel):
    id: str
    email: str
    display_name: str
    role: str
    is_active: bool
    message: str = ""


class OrgSettings(BaseModel):
    mastery_threshold: float = 0.7
    auto_approve_content: bool = False
    stale_session_days: int = 7
    max_remediation_loops: int = 3


class OrgSettingsResponse(BaseModel):
    org_id: str
    settings: OrgSettings


class BulkEnrollUser(BaseModel):
    email: str
    display_name: str
    role: str = "learner"


class BulkEnrollRequest(BaseModel):
    users: list[BulkEnrollUser] = Field(..., max_length=500)


class BulkEnrollResponse(BaseModel):
    created: int
    skipped: int
    errors: list[str]


# ── User Management ──────────────────────────────────────────────────────────

@router.get("/users", response_model=UserListResponse, summary="List users")
async def list_users(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: CurrentUser = Depends(require_role("admin")),
    db: AsyncSession = Depends(get_db),
):
    offset = (page - 1) * page_size
    result = await db.execute(
        select(User).order_by(User.created_at.desc()).offset(offset).limit(page_size)
    )
    users = result.scalars().all()

    count_result = await db.execute(select(func.count(User.id)))
    total = count_result.scalar() or 0

    return UserListResponse(
        users=[
            UserListItem(
                id=str(u.id), email=u.email, display_name=u.display_name,
                role=u.role, is_active=u.is_active,
            )
            for u in users
        ],
        total=total, page=page, page_size=page_size,
    )


@router.post("/users", response_model=UserResponse, status_code=201, summary="Create user")
async def create_user(
    body: CreateUserRequest,
    user: CurrentUser = Depends(require_role("admin")),
    db: AsyncSession = Depends(get_db),
):
    existing = await db.execute(select(User).where(User.email == body.email.lower()))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Email already exists")

    new_user = User(
        id=uuid.uuid4(), email=body.email.lower(), display_name=body.display_name,
        role=body.role, hashed_password=hash_password(body.password),
        email_verified=True, is_active=True,
    )
    db.add(new_user)
    await db.flush()

    return UserResponse(
        id=str(new_user.id), email=new_user.email, display_name=new_user.display_name,
        role=new_user.role, is_active=True, message="User created",
    )


@router.patch("/users/{user_id}", response_model=UserResponse, summary="Update user")
async def update_user(
    user_id: str,
    body: UpdateUserRequest,
    user: CurrentUser = Depends(require_role("admin")),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.id == uuid.UUID(user_id)))
    target = result.scalar_one_or_none()
    if target is None:
        raise HTTPException(status_code=404, detail="User not found")

    if body.role is not None:
        target.role = body.role
    if body.is_active is not None:
        target.is_active = body.is_active

    await db.flush()
    action = "updated"
    if body.is_active is False:
        action = "deactivated"

    return UserResponse(
        id=str(target.id), email=target.email, display_name=target.display_name,
        role=target.role, is_active=target.is_active, message=f"User {action}",
    )


# ── Organization Settings ────────────────────────────────────────────────────

@router.get("/orgs/{org_id}/settings", response_model=OrgSettingsResponse, summary="Get org settings")
async def get_org_settings(
    org_id: str,
    user: CurrentUser = Depends(require_role("admin")),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Organization).where(Organization.id == uuid.UUID(org_id)))
    org = result.scalar_one_or_none()
    if org is None:
        raise HTTPException(status_code=404, detail="Organization not found")

    settings_data = json.loads(org.settings) if org.settings else {}
    return OrgSettingsResponse(org_id=org_id, settings=OrgSettings(**settings_data))


@router.patch("/orgs/{org_id}/settings", response_model=OrgSettingsResponse, summary="Update org settings")
async def update_org_settings(
    org_id: str,
    body: OrgSettings,
    user: CurrentUser = Depends(require_role("admin")),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Organization).where(Organization.id == uuid.UUID(org_id)))
    org = result.scalar_one_or_none()
    if org is None:
        raise HTTPException(status_code=404, detail="Organization not found")

    org.settings = json.dumps(body.model_dump())
    await db.flush()
    log.info("org_settings_updated", org_id=org_id, changed_by=user.sub)

    return OrgSettingsResponse(org_id=org_id, settings=body)


# ── Bulk Enrollment ───────────────────────────────────────────────────────────

@router.post("/bulk-enroll", response_model=BulkEnrollResponse, summary="Bulk enroll users")
async def bulk_enroll(
    body: BulkEnrollRequest,
    user: CurrentUser = Depends(require_role("admin")),
    db: AsyncSession = Depends(get_db),
):
    created = 0
    skipped = 0
    errors: list[str] = []

    for entry in body.users:
        email = entry.email.strip().lower()
        existing = await db.execute(select(User).where(User.email == email))
        if existing.scalar_one_or_none():
            skipped += 1
            continue

        try:
            new_user = User(
                id=uuid.uuid4(), email=email, display_name=entry.display_name,
                role=entry.role, hashed_password=hash_password("TempPass1!"),
                email_verified=False, is_active=True,
            )
            db.add(new_user)
            await db.flush()
            created += 1
        except Exception as exc:
            errors.append(f"{email}: {str(exc)}")

    log.info("bulk_enroll", created=created, skipped=skipped, errors=len(errors))
    return BulkEnrollResponse(created=created, skipped=skipped, errors=errors)
