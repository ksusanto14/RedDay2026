"""
Learner Profile router (US-019).

Endpoints:
  GET   /v1/profile        — retrieve current learner's profile
  POST  /v1/profile        — create or update (upsert) learner profile
  PATCH /v1/profile/goals  — update goals and trigger re-planning (US-020 stub)
"""
import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.middleware.auth import CurrentUser, get_current_user
from packages.db.models.learner_profile import LearnerProfile
from packages.db.session import get_db
from packages.shared.cache import CacheService, TTL_LEARNER_PROFILE
from packages.shared.logging import get_logger

log = get_logger(__name__)
router = APIRouter(prefix="/v1/profile", tags=["profile"])


# ── Schemas ───────────────────────────────────────────────────────────────────

class CompetencyNode(BaseModel):
    score: float = Field(..., ge=0.0, le=1.0)
    confidence: float = Field(..., ge=0.0, le=1.0)
    evidence: str = ""


class LearningGoal(BaseModel):
    domain: str
    target_role: str = ""


class ProfileUpsertRequest(BaseModel):
    goals: list[LearningGoal] = Field(default_factory=list)
    weekly_availability_hours: float = Field(5.0, ge=1.0, le=80.0)
    preferred_formats: list[str] = Field(default_factory=lambda: ["text", "exercise", "example"])
    competency_nodes: dict[str, CompetencyNode] = Field(default_factory=dict)


class ProfileResponse(BaseModel):
    user_id: str
    goals: list[dict]
    weekly_availability_hours: float
    preferred_formats: list[str]
    competency_nodes: dict[str, dict]
    onboarding_completed_at: datetime | None = None
    needs_replanning: bool = False


class GoalUpdateRequest(BaseModel):
    goals: list[LearningGoal]


# ── Helpers ───────────────────────────────────────────────────────────────────

def _cache_key(user_id: str) -> str:
    return f"profile:{user_id}"


def _profile_to_response(p: LearnerProfile) -> ProfileResponse:
    return ProfileResponse(
        user_id=str(p.user_id),
        goals=json.loads(p.goals_json) if p.goals_json else [],
        weekly_availability_hours=p.weekly_availability_hours,
        preferred_formats=json.loads(p.preferred_formats_json) if p.preferred_formats_json else [],
        competency_nodes=json.loads(p.competency_model_json) if p.competency_model_json else {},
        onboarding_completed_at=p.onboarding_completed_at,
        needs_replanning=p.needs_replanning,
    )


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("", response_model=ProfileResponse, summary="Get learner profile")
async def get_profile(
    request: Request,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Try cache first
    cache: CacheService | None = getattr(request.app.state, "cache", None)
    if cache:
        cached = await cache.get("profiles", _cache_key(user.sub))
        if cached:
            return ProfileResponse(**cached)

    # DB lookup
    result = await db.execute(
        select(LearnerProfile).where(LearnerProfile.user_id == uuid.UUID(user.sub))
    )
    profile = result.scalar_one_or_none()
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile not found. Complete onboarding first.")

    resp = _profile_to_response(profile)

    # Populate cache
    if cache:
        await cache.set("profiles", _cache_key(user.sub), resp.model_dump(mode="json"), ttl=TTL_LEARNER_PROFILE)

    return resp


@router.post(
    "",
    response_model=ProfileResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create or update learner profile",
)
async def upsert_profile(
    body: ProfileUpsertRequest,
    request: Request,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    user_uuid = uuid.UUID(user.sub)

    result = await db.execute(
        select(LearnerProfile).where(LearnerProfile.user_id == user_uuid)
    )
    profile = result.scalar_one_or_none()

    if profile is None:
        profile = LearnerProfile(
            user_id=user_uuid,
            goals_json=json.dumps([g.model_dump() for g in body.goals]),
            weekly_availability_hours=body.weekly_availability_hours,
            preferred_formats_json=json.dumps(body.preferred_formats),
            competency_model_json=json.dumps({k: v.model_dump() for k, v in body.competency_nodes.items()}),
            onboarding_completed_at=datetime.now(timezone.utc),
            needs_replanning=False,
        )
        db.add(profile)
    else:
        profile.goals_json = json.dumps([g.model_dump() for g in body.goals])
        profile.weekly_availability_hours = body.weekly_availability_hours
        profile.preferred_formats_json = json.dumps(body.preferred_formats)
        profile.competency_model_json = json.dumps({k: v.model_dump() for k, v in body.competency_nodes.items()})
        profile.onboarding_completed_at = profile.onboarding_completed_at or datetime.now(timezone.utc)

    await db.flush()

    # Invalidate cache
    cache: CacheService | None = getattr(request.app.state, "cache", None)
    if cache:
        await cache.delete("profiles", _cache_key(user.sub))

    log.info("profile_upserted", user_id=user.sub)
    return _profile_to_response(profile)


@router.patch(
    "/goals",
    response_model=ProfileResponse,
    summary="Update goals and trigger re-planning",
)
async def update_goals(
    body: GoalUpdateRequest,
    request: Request,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(LearnerProfile).where(LearnerProfile.user_id == uuid.UUID(user.sub))
    )
    profile = result.scalar_one_or_none()
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile not found")

    profile.goals_json = json.dumps([g.model_dump() for g in body.goals])
    profile.needs_replanning = True
    await db.flush()

    # Invalidate cache
    cache: CacheService | None = getattr(request.app.state, "cache", None)
    if cache:
        await cache.delete("profiles", _cache_key(user.sub))

    log.info("goals_updated", user_id=user.sub, needs_replanning=True)
    return _profile_to_response(profile)
