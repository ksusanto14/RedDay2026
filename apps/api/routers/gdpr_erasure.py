"""
GDPR Erasure router (US-057).

Endpoints:
  POST   /v1/users/me/deletion-request  — request account deletion (30-day grace)
  DELETE /v1/users/me/deletion-request  — cancel a pending deletion
  POST   /v1/admin/users/{userId}/erase — admin-triggered immediate erasure
"""
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.middleware.auth import CurrentUser, get_current_user, require_role
from packages.db.models.ace_session import AceSession
from packages.db.models.assessment import AssessmentResult
from packages.db.models.curriculum import CurriculumPlan
from packages.db.models.learner_profile import LearnerProfile
from packages.db.models.lesson import LessonContent
from packages.db.models.user import User
from packages.db.session import get_db
from packages.shared.logging import get_logger

log = get_logger(__name__)
router = APIRouter(tags=["gdpr"])

GRACE_PERIOD_DAYS = 30


class DeletionRequestResponse(BaseModel):
    status: str
    grace_period_ends: str | None = None
    message: str


class ErasureResponse(BaseModel):
    user_id: str
    status: str
    fields_erased: list[str]
    message: str


# ── Learner self-service ──────────────────────────────────────────────────────

@router.post(
    "/v1/users/me/deletion-request",
    response_model=DeletionRequestResponse,
    summary="Request account deletion (30-day grace period)",
)
async def request_deletion(
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.id == uuid.UUID(user.sub)))
    db_user = result.scalar_one_or_none()
    if db_user is None:
        raise HTTPException(status_code=404, detail="User not found")

    if db_user.deletion_requested_at:
        ends = db_user.deletion_requested_at + timedelta(days=GRACE_PERIOD_DAYS)
        return DeletionRequestResponse(
            status="pending_deletion",
            grace_period_ends=ends.isoformat(),
            message="Deletion already requested. Cancel before the grace period ends to keep your account.",
        )

    db_user.deletion_requested_at = datetime.now(timezone.utc)
    await db.flush()

    ends = db_user.deletion_requested_at + timedelta(days=GRACE_PERIOD_DAYS)
    log.info("deletion_requested", user_id=user.sub, grace_ends=ends.isoformat())

    return DeletionRequestResponse(
        status="pending_deletion",
        grace_period_ends=ends.isoformat(),
        message=f"Deletion request received. Your data will be erased after {GRACE_PERIOD_DAYS} days. You can cancel anytime before then.",
    )


@router.delete(
    "/v1/users/me/deletion-request",
    response_model=DeletionRequestResponse,
    summary="Cancel a pending deletion request",
)
async def cancel_deletion(
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.id == uuid.UUID(user.sub)))
    db_user = result.scalar_one_or_none()
    if db_user is None:
        raise HTTPException(status_code=404, detail="User not found")

    if not db_user.deletion_requested_at:
        return DeletionRequestResponse(
            status="active", message="No pending deletion request to cancel.",
        )

    db_user.deletion_requested_at = None
    await db.flush()
    log.info("deletion_cancelled", user_id=user.sub)

    return DeletionRequestResponse(
        status="active", message="Deletion request cancelled. Your account is active.",
    )


# ── Admin immediate erasure ───────────────────────────────────────────────────

@router.post(
    "/v1/admin/users/{user_id}/erase",
    response_model=ErasureResponse,
    summary="Admin: immediately erase a user's PII",
)
async def admin_erase_user(
    user_id: str,
    admin: CurrentUser = Depends(require_role("admin")),
    db: AsyncSession = Depends(get_db),
):
    target_uuid = uuid.UUID(user_id)
    result = await db.execute(select(User).where(User.id == target_uuid))
    db_user = result.scalar_one_or_none()
    if db_user is None:
        raise HTTPException(status_code=404, detail="User not found")

    erased_fields = await _erase_user_data(db, db_user)

    log.info("user_erased", user_id=user_id, erased_by=admin.sub, fields=erased_fields)

    return ErasureResponse(
        user_id=user_id,
        status="erased",
        fields_erased=erased_fields,
        message="User PII erased. Anonymized aggregate data retained.",
    )


async def _erase_user_data(db: AsyncSession, user: User) -> list[str]:
    """Zero out PII fields and revoke access. Returns list of erased field names."""
    erased = []

    # Zero PII
    user.email = f"erased-{user.id}@deleted.ace.app"
    erased.append("email")
    user.display_name = "[Deleted User]"
    erased.append("display_name")
    user.hashed_password = None
    erased.append("hashed_password")
    user.google_sub = None
    user.microsoft_sub = None
    user.is_active = False
    erased.append("is_active")
    user.email_verified = False

    # Delete learner profile competency data
    profile_result = await db.execute(
        select(LearnerProfile).where(LearnerProfile.user_id == user.id)
    )
    profile = profile_result.scalar_one_or_none()
    if profile:
        profile.goals_json = None
        profile.competency_model_json = None
        erased.append("learner_profile")

    await db.flush()
    return erased
