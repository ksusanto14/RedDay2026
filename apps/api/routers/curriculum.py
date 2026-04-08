"""
Curriculum router (US-023, US-024, US-026).

Endpoints:
  POST  /v1/curriculum/generate             — generate a curriculum from profile
  GET   /v1/curriculum/{plan_id}            — retrieve a curriculum plan
  POST  /v1/curriculum/{plan_id}/approve    — approve draft → active
  POST  /v1/curriculum/{plan_id}/reject     — reject draft → trigger re-plan
  GET   /v1/curriculum/{plan_id}/schedule   — get weekly schedule
"""
import json
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.middleware.auth import CurrentUser, get_current_user
from packages.agents.base import AgentTaskMessage
from packages.agents.planner import PlannerAgent
from packages.db.models.curriculum import CurriculumPlan, CurriculumUnit
from packages.db.models.learner_profile import LearnerProfile
from packages.db.session import get_db
from packages.shared.logging import get_logger

log = get_logger(__name__)
router = APIRouter(prefix="/v1/curriculum", tags=["curriculum"])


# ── Schemas ───────────────────────────────────────────────────────────────────

class GeneratePlanRequest(BaseModel):
    domain: str = "software_engineering"


class UnitResponse(BaseModel):
    id: str
    title: str
    estimated_duration_minutes: int
    difficulty: int
    status: str
    position: int
    rationale: str | None = None


class PlanResponse(BaseModel):
    plan_id: str
    status: str
    rationale: str | None = None
    total_units: int
    total_weeks: int
    units: list[UnitResponse]


class ScheduleWeek(BaseModel):
    week: int
    units: list[str]
    total_minutes: int


class ScheduleResponse(BaseModel):
    plan_id: str
    weekly_hours: float
    weeks: list[ScheduleWeek]


class ActionResponse(BaseModel):
    plan_id: str
    status: str
    message: str


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post(
    "/generate",
    response_model=PlanResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate a curriculum plan from learner profile",
)
async def generate_plan(
    body: GeneratePlanRequest,
    request: Request,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    user_uuid = uuid.UUID(user.sub)

    # Load learner profile
    result = await db.execute(
        select(LearnerProfile).where(LearnerProfile.user_id == user_uuid)
    )
    profile = result.scalar_one_or_none()
    if profile is None:
        raise HTTPException(status_code=404, detail="Complete onboarding first")

    # Load knowledge graph nodes for domain
    from scripts.seed import get_all_seed_nodes
    seed_nodes = [n for n in get_all_seed_nodes() if n.domain == body.domain]
    if not seed_nodes:
        raise HTTPException(status_code=400, detail=f"Unknown domain: {body.domain}")

    graph_node_dicts = [
        {"id": n.id, "label": n.label, "depth_level": n.depth_level, "prerequisites": n.prerequisites}
        for n in seed_nodes
    ]

    competency_nodes = json.loads(profile.competency_model_json) if profile.competency_model_json else {}

    # Run the planner agent
    planner = PlannerAgent()
    message = AgentTaskMessage(
        session_id=str(user_uuid),
        agent_name="planner",
        task_type="generate_plan",
        payload={
            "domain": body.domain,
            "weekly_availability_hours": profile.weekly_availability_hours,
            "competency_nodes": competency_nodes,
            "graph_nodes": graph_node_dicts,
            "mode": "mock",
        },
    )
    agent_result = await planner.run(message)
    output = agent_result.output

    # Persist plan to DB
    plan = CurriculumPlan(
        id=uuid.UUID(output["plan_id"]),
        learner_id=user_uuid,
        status="draft",
        rationale=output["rationale"],
        weekly_schedule_json=json.dumps(output["weekly_schedule"]),
        version=1,
    )
    db.add(plan)
    await db.flush()

    # Persist units
    units_response: list[UnitResponse] = []
    for u in output["units"]:
        unit = CurriculumUnit(
            id=uuid.UUID(u["id"]),
            plan_id=plan.id,
            knowledge_node_id=uuid.UUID(u["knowledge_node_id"]) if u.get("knowledge_node_id") else None,
            title=u["title"],
            estimated_duration_minutes=u["estimated_duration_minutes"],
            difficulty=u["difficulty"],
            status=u["status"],
            instructor_locked=False,
            rationale=u.get("rationale"),
            position=u["position"],
            prerequisites_json=u.get("prerequisites_json", "[]"),
        )
        db.add(unit)
        units_response.append(UnitResponse(
            id=u["id"],
            title=u["title"],
            estimated_duration_minutes=u["estimated_duration_minutes"],
            difficulty=u["difficulty"],
            status=u["status"],
            position=u["position"],
            rationale=u.get("rationale"),
        ))

    await db.flush()
    log.info("curriculum_persisted", plan_id=str(plan.id), units=len(units_response))

    return PlanResponse(
        plan_id=str(plan.id),
        status=plan.status,
        rationale=plan.rationale,
        total_units=len(units_response),
        total_weeks=output["total_weeks"],
        units=units_response,
    )


@router.get(
    "/{plan_id}",
    response_model=PlanResponse,
    summary="Get a curriculum plan",
)
async def get_plan(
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

    units_result = await db.execute(
        select(CurriculumUnit)
        .where(CurriculumUnit.plan_id == plan.id)
        .order_by(CurriculumUnit.position)
    )
    units = units_result.scalars().all()

    return PlanResponse(
        plan_id=str(plan.id),
        status=plan.status,
        rationale=plan.rationale,
        total_units=len(units),
        total_weeks=len(json.loads(plan.weekly_schedule_json)) if plan.weekly_schedule_json else 0,
        units=[
            UnitResponse(
                id=str(u.id), title=u.title,
                estimated_duration_minutes=u.estimated_duration_minutes,
                difficulty=u.difficulty, status=u.status,
                position=u.position, rationale=u.rationale,
            )
            for u in units
        ],
    )


@router.post(
    "/{plan_id}/approve",
    response_model=ActionResponse,
    summary="Approve a draft curriculum plan",
)
async def approve_plan(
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
    if plan.status != "draft":
        raise HTTPException(status_code=400, detail=f"Can only approve draft plans (current: {plan.status})")

    plan.status = "active"
    await db.flush()

    log.info("plan_approved", plan_id=plan_id)
    return ActionResponse(plan_id=plan_id, status="active", message="Curriculum plan activated")


@router.post(
    "/{plan_id}/reject",
    response_model=ActionResponse,
    summary="Reject a draft plan (triggers re-generation)",
)
async def reject_plan(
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

    plan.status = "archived"
    await db.flush()

    log.info("plan_rejected", plan_id=plan_id)
    return ActionResponse(plan_id=plan_id, status="archived", message="Plan rejected. Generate a new one.")


@router.get(
    "/{plan_id}/schedule",
    response_model=ScheduleResponse,
    summary="Get weekly schedule for a plan",
)
async def get_schedule(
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

    weeks_data = json.loads(plan.weekly_schedule_json) if plan.weekly_schedule_json else []

    return ScheduleResponse(
        plan_id=str(plan.id),
        weekly_hours=10.0,
        weeks=[ScheduleWeek(**w) for w in weeks_data],
    )
