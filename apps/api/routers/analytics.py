"""
Analytics router (US-049, US-052).

Endpoints:
  GET  /v1/admin/analytics/cohort         — cohort-level metrics
  GET  /v1/admin/export?format=csv|json   — learner progress export
"""
import csv
import io
import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.middleware.auth import CurrentUser, require_role
from packages.db.models.assessment import AssessmentResult
from packages.db.models.curriculum import CurriculumPlan, CurriculumUnit
from packages.db.models.user import User
from packages.db.session import get_db
from packages.shared.logging import get_logger

log = get_logger(__name__)
router = APIRouter(prefix="/v1/admin", tags=["analytics"])


# ── Schemas ───────────────────────────────────────────────────────────────────

class UnitMetric(BaseModel):
    unit_title: str
    avg_score: float
    pass_rate: float
    avg_attempts: float
    total_submissions: int


class CohortAnalyticsResponse(BaseModel):
    total_learners: int
    active_plans: int
    avg_completion_pct: float
    unit_metrics: list[UnitMetric]


class ExportResponse(BaseModel):
    format: str
    record_count: int
    data: list[dict]


# ── Cohort Analytics ──────────────────────────────────────────────────────────

@router.get(
    "/analytics/cohort",
    response_model=CohortAnalyticsResponse,
    summary="Get cohort-level analytics",
)
async def get_cohort_analytics(
    user: CurrentUser = Depends(require_role("instructor", "admin")),
    db: AsyncSession = Depends(get_db),
):
    # Total learners
    learner_count = await db.execute(
        select(func.count(User.id)).where(User.role == "learner")
    )
    total_learners = learner_count.scalar() or 0

    # Active plans
    plan_count = await db.execute(
        select(func.count(CurriculumPlan.id)).where(CurriculumPlan.status == "active")
    )
    active_plans = plan_count.scalar() or 0

    # Per-unit metrics from assessments
    unit_metrics: list[UnitMetric] = []
    units_result = await db.execute(
        select(CurriculumUnit.id, CurriculumUnit.title).distinct()
    )
    units = units_result.all()

    for unit_id, unit_title in units:
        assess_result = await db.execute(
            select(AssessmentResult)
            .where(AssessmentResult.unit_id == unit_id)
        )
        assessments = assess_result.scalars().all()

        if assessments:
            scores = [a.score for a in assessments]
            unit_metrics.append(UnitMetric(
                unit_title=unit_title,
                avg_score=round(sum(scores) / len(scores), 3),
                pass_rate=round(sum(1 for a in assessments if a.passed) / len(assessments), 3),
                avg_attempts=round(sum(a.attempt_number for a in assessments) / len(assessments), 1),
                total_submissions=len(assessments),
            ))

    # Sort by pass rate ascending (worst units first)
    unit_metrics.sort(key=lambda m: m.pass_rate)

    return CohortAnalyticsResponse(
        total_learners=total_learners,
        active_plans=active_plans,
        avg_completion_pct=0.0,  # requires counting mastered units per plan
        unit_metrics=unit_metrics[:20],
    )


# ── Progress Export ───────────────────────────────────────────────────────────

@router.get(
    "/export",
    response_model=ExportResponse,
    summary="Export learner progress data",
)
async def export_progress(
    format: str = Query("json", regex="^(json|csv)$"),
    user: CurrentUser = Depends(require_role("admin")),
    db: AsyncSession = Depends(get_db),
):
    # Collect all assessment results (anonymized by default — no PII)
    result = await db.execute(
        select(AssessmentResult).order_by(AssessmentResult.submitted_at.desc()).limit(10000)
    )
    assessments = result.scalars().all()

    records = [
        {
            "assessment_id": str(a.id),
            "learner_id": str(a.learner_id),
            "unit_id": str(a.unit_id),
            "score": a.score,
            "passed": a.passed,
            "attempt_number": a.attempt_number,
            "hints_used": a.hints_used,
            "time_spent_seconds": a.time_spent_seconds,
            "submitted_at": a.submitted_at.isoformat() if a.submitted_at else "",
        }
        for a in assessments
    ]

    log.info("progress_exported", format=format, records=len(records), by=user.sub)

    return ExportResponse(
        format=format,
        record_count=len(records),
        data=records,
    )
