"""
GDPR data export router (US-056).

Endpoints:
  POST /v1/users/me/data-export  — request a full data export
"""
import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.middleware.auth import CurrentUser, get_current_user
from packages.db.models.ace_session import AceSession
from packages.db.models.assessment import AssessmentResult
from packages.db.models.curriculum import CurriculumPlan, CurriculumUnit
from packages.db.models.learner_profile import LearnerProfile
from packages.db.models.user import User
from packages.db.session import get_db
from packages.shared.logging import get_logger

log = get_logger(__name__)
router = APIRouter(prefix="/v1/users/me", tags=["gdpr"])


class ExportResponse(BaseModel):
    status: str
    export_data: dict
    generated_at: str


@router.post(
    "/data-export",
    response_model=ExportResponse,
    summary="Export all personal data (GDPR right of access)",
)
async def export_data(
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    user_uuid = uuid.UUID(user.sub)

    # Collect all user data
    export: dict = {"user_id": user.sub, "exported_at": datetime.now(timezone.utc).isoformat()}

    # User profile
    user_result = await db.execute(select(User).where(User.id == user_uuid))
    db_user = user_result.scalar_one_or_none()
    if db_user:
        export["user"] = {
            "email": db_user.email,
            "display_name": db_user.display_name,
            "role": db_user.role,
            "created_at": db_user.created_at.isoformat() if db_user.created_at else None,
        }

    # Learner profile
    profile_result = await db.execute(
        select(LearnerProfile).where(LearnerProfile.user_id == user_uuid)
    )
    profile = profile_result.scalar_one_or_none()
    if profile:
        export["learner_profile"] = {
            "goals": json.loads(profile.goals_json) if profile.goals_json else [],
            "weekly_availability_hours": profile.weekly_availability_hours,
            "competency_model": json.loads(profile.competency_model_json) if profile.competency_model_json else {},
            "onboarding_completed_at": profile.onboarding_completed_at.isoformat() if profile.onboarding_completed_at else None,
        }

    # Curriculum plans
    plans_result = await db.execute(
        select(CurriculumPlan).where(CurriculumPlan.learner_id == user_uuid)
    )
    plans = plans_result.scalars().all()
    export["curriculum_plans"] = []
    for plan in plans:
        units_result = await db.execute(
            select(CurriculumUnit).where(CurriculumUnit.plan_id == plan.id)
        )
        units = units_result.scalars().all()
        export["curriculum_plans"].append({
            "plan_id": str(plan.id),
            "status": plan.status,
            "version": plan.version,
            "rationale": plan.rationale,
            "units": [{"title": u.title, "status": u.status, "difficulty": u.difficulty} for u in units],
        })

    # Assessments
    assess_result = await db.execute(
        select(AssessmentResult).where(AssessmentResult.learner_id == user_uuid)
    )
    assessments = assess_result.scalars().all()
    export["assessments"] = [
        {
            "assessment_id": str(a.id),
            "unit_id": str(a.unit_id),
            "score": a.score,
            "passed": a.passed,
            "feedback": a.feedback,
            "attempt_number": a.attempt_number,
            "submitted_at": a.submitted_at.isoformat() if a.submitted_at else None,
        }
        for a in assessments
    ]

    # Sessions
    sessions_result = await db.execute(
        select(AceSession).where(AceSession.user_id == user_uuid)
    )
    sessions = sessions_result.scalars().all()
    export["sessions"] = [
        {"session_id": str(s.id), "state": s.state}
        for s in sessions
    ]

    log.info("gdpr_data_exported", user_id=user.sub, sections=list(export.keys()))

    return ExportResponse(
        status="complete",
        export_data=export,
        generated_at=export["exported_at"],
    )
