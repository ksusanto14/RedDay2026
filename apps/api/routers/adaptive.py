"""
Adaptive loop router (US-039, US-040, US-041).

Endpoints:
  POST /v1/curriculum/{planId}/remediate/{unitId}  — generate remediation lesson
  POST /v1/curriculum/{planId}/skip/{unitId}       — skip a mastered unit
  POST /v1/curriculum/{planId}/apply-diff           — apply a CurriculumDiff
  GET  /v1/curriculum/{planId}/history              — version history
  POST /v1/curriculum/{planId}/rollback/{version}   — rollback to a version
"""
import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.middleware.auth import CurrentUser, get_current_user
from packages.db.models.curriculum import CurriculumPlan, CurriculumPlanVersion, CurriculumUnit
from packages.db.session import get_db
from packages.shared.logging import get_logger

log = get_logger(__name__)
router = APIRouter(prefix="/v1/curriculum", tags=["adaptive"])


# ── Schemas ───────────────────────────────────────────────────────────────────

class RemediationResponse(BaseModel):
    unit_id: str
    message: str
    remediation_content: str


class SkipResponse(BaseModel):
    unit_id: str
    status: str
    reason: str


class DiffChangeRequest(BaseModel):
    action: str  # insert | skip | regenerate | reorder
    unit_id: str | None = None
    unit_title: str = ""
    reason: str = ""
    position: int | None = None


class ApplyDiffRequest(BaseModel):
    changes: list[DiffChangeRequest]
    overall_rationale: str = ""


class ApplyDiffResponse(BaseModel):
    plan_id: str
    new_version: int
    changes_applied: int
    message: str


class VersionResponse(BaseModel):
    version_number: int
    change_summary: str | None
    created_at: str


class HistoryResponse(BaseModel):
    plan_id: str
    current_version: int
    versions: list[VersionResponse]


class RollbackResponse(BaseModel):
    plan_id: str
    rolled_back_to: int
    message: str


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post(
    "/{plan_id}/remediate/{unit_id}",
    response_model=RemediationResponse,
    summary="Generate a remediation lesson for a failed unit",
)
async def remediate_unit(
    plan_id: str,
    unit_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(CurriculumUnit).where(CurriculumUnit.id == uuid.UUID(unit_id))
    )
    unit = result.scalar_one_or_none()
    if unit is None:
        raise HTTPException(status_code=404, detail="Unit not found")

    # Generate focused remediation content (mock)
    remediation = (
        f"## Review: {unit.title}\n\n"
        f"Let's review the key concepts from {unit.title} that need reinforcement.\n\n"
        f"### Focus Areas\n\n"
        f"Based on your quiz results, here are the areas to strengthen:\n\n"
        f"1. **Core concept** — Review the foundational principles\n"
        f"2. **Application** — Practice applying these concepts\n"
        f"3. **Common pitfalls** — Avoid these frequent mistakes\n\n"
        f"Take your time with this review. When you're ready, a shorter re-assessment will follow."
    )

    log.info("remediation_generated", plan_id=plan_id, unit_id=unit_id)
    return RemediationResponse(
        unit_id=unit_id,
        message="Let's review a few things before moving on",
        remediation_content=remediation,
    )


@router.post(
    "/{plan_id}/skip/{unit_id}",
    response_model=SkipResponse,
    summary="Skip a unit the learner has already mastered",
)
async def skip_unit(
    plan_id: str,
    unit_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(CurriculumUnit).where(CurriculumUnit.id == uuid.UUID(unit_id))
    )
    unit = result.scalar_one_or_none()
    if unit is None:
        raise HTTPException(status_code=404, detail="Unit not found")

    if unit.instructor_locked:
        raise HTTPException(status_code=400, detail="Cannot skip instructor-locked unit")

    unit.status = "skipped"
    await db.flush()

    log.info("unit_skipped", plan_id=plan_id, unit_id=unit_id, title=unit.title)
    return SkipResponse(
        unit_id=unit_id,
        status="skipped",
        reason=f"Mastered — skipped '{unit.title}' based on diagnostic performance",
    )


@router.post(
    "/{plan_id}/apply-diff",
    response_model=ApplyDiffResponse,
    summary="Apply a CurriculumDiff (version the plan first)",
)
async def apply_diff(
    plan_id: str,
    body: ApplyDiffRequest,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(CurriculumPlan).where(CurriculumPlan.id == uuid.UUID(plan_id))
    )
    plan = result.scalar_one_or_none()
    if plan is None:
        raise HTTPException(status_code=404, detail="Plan not found")

    # Snapshot current state before applying diff
    units_result = await db.execute(
        select(CurriculumUnit).where(CurriculumUnit.plan_id == plan.id).order_by(CurriculumUnit.position)
    )
    units = units_result.scalars().all()

    snapshot = {
        "version": plan.version,
        "status": plan.status,
        "units": [
            {"id": str(u.id), "title": u.title, "status": u.status, "position": u.position}
            for u in units
        ],
    }

    version_entry = CurriculumPlanVersion(
        id=uuid.uuid4(),
        plan_id=plan.id,
        version_number=plan.version,
        snapshot_json=json.dumps(snapshot),
        change_summary=body.overall_rationale,
        created_at=datetime.now(timezone.utc),
    )
    db.add(version_entry)

    # Apply changes
    applied = 0
    for change in body.changes:
        if change.action == "skip" and change.unit_id:
            for u in units:
                if str(u.id) == change.unit_id and not u.instructor_locked:
                    u.status = "skipped"
                    applied += 1
        elif change.action == "insert":
            new_unit = CurriculumUnit(
                id=uuid.uuid4(),
                plan_id=plan.id,
                title=change.unit_title,
                estimated_duration_minutes=30,
                difficulty=2,
                status="available",
                instructor_locked=False,
                rationale=change.reason,
                position=change.position or len(units),
            )
            db.add(new_unit)
            applied += 1
        elif change.action == "regenerate" and change.unit_id:
            # Mark unit for content regeneration (actual regen happens on next lesson request)
            for u in units:
                if str(u.id) == change.unit_id:
                    u.status = "available"  # reset to available for re-learning
                    applied += 1

    plan.version += 1
    await db.flush()

    log.info("diff_applied", plan_id=plan_id, version=plan.version, changes=applied)
    return ApplyDiffResponse(
        plan_id=plan_id,
        new_version=plan.version,
        changes_applied=applied,
        message=f"Applied {applied} changes. Plan is now version {plan.version}.",
    )


@router.get(
    "/{plan_id}/history",
    response_model=HistoryResponse,
    summary="Get curriculum plan version history",
)
async def get_history(
    plan_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(CurriculumPlan).where(CurriculumPlan.id == uuid.UUID(plan_id))
    )
    plan = result.scalar_one_or_none()
    if plan is None:
        raise HTTPException(status_code=404, detail="Plan not found")

    versions_result = await db.execute(
        select(CurriculumPlanVersion)
        .where(CurriculumPlanVersion.plan_id == plan.id)
        .order_by(CurriculumPlanVersion.version_number)
    )
    versions = versions_result.scalars().all()

    return HistoryResponse(
        plan_id=plan_id,
        current_version=plan.version,
        versions=[
            VersionResponse(
                version_number=v.version_number,
                change_summary=v.change_summary,
                created_at=v.created_at.isoformat() if v.created_at else "",
            )
            for v in versions
        ],
    )


@router.post(
    "/{plan_id}/rollback/{version}",
    response_model=RollbackResponse,
    summary="Rollback to a previous plan version",
)
async def rollback_plan(
    plan_id: str,
    version: int,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(CurriculumPlanVersion)
        .where(CurriculumPlanVersion.plan_id == uuid.UUID(plan_id))
        .where(CurriculumPlanVersion.version_number == version)
    )
    version_entry = result.scalar_one_or_none()
    if version_entry is None:
        raise HTTPException(status_code=404, detail=f"Version {version} not found")

    snapshot = json.loads(version_entry.snapshot_json)

    # Restore unit states from snapshot
    for unit_snap in snapshot.get("units", []):
        unit_result = await db.execute(
            select(CurriculumUnit).where(CurriculumUnit.id == uuid.UUID(unit_snap["id"]))
        )
        unit = unit_result.scalar_one_or_none()
        if unit:
            unit.status = unit_snap["status"]
            unit.position = unit_snap["position"]

    # Update plan version
    plan_result = await db.execute(
        select(CurriculumPlan).where(CurriculumPlan.id == uuid.UUID(plan_id))
    )
    plan = plan_result.scalar_one_or_none()
    if plan:
        plan.version = version

    await db.flush()
    log.info("plan_rolled_back", plan_id=plan_id, version=version)

    return RollbackResponse(
        plan_id=plan_id,
        rolled_back_to=version,
        message=f"Plan restored to version {version}",
    )
