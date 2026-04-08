"""
Lessons router (US-027, US-031).

Endpoints:
  GET /v1/lessons/{unit_id}?format=explain|example  — get or generate lesson content
"""
import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.middleware.auth import CurrentUser, get_current_user
from packages.agents.base import AgentTaskMessage
from packages.agents.content import ContentAgent
from packages.db.models.curriculum import CurriculumUnit
from packages.db.models.lesson import LessonContent
from packages.db.session import get_db
from packages.shared.cache import CacheService, TTL_LESSON_CONTENT
from packages.shared.logging import get_logger
from packages.shared.security import sha256_hex

log = get_logger(__name__)
router = APIRouter(prefix="/v1/lessons", tags=["lessons"])


# ── Schemas ───────────────────────────────────────────────────────────────────

class QuizQuestion(BaseModel):
    id: str
    prompt: str
    type: str
    options: list[str]


class LessonResponse(BaseModel):
    content_id: str
    unit_id: str
    format: str
    body: str
    quiz: dict | None = None
    generated_at: str
    from_cache: bool = False


# ── Endpoint ──────────────────────────────────────────────────────────────────

@router.get(
    "/{unit_id}",
    response_model=LessonResponse,
    summary="Get or generate lesson content for a unit",
)
async def get_lesson(
    unit_id: str,
    format: str = Query("explain", regex="^(explain|example|exercise)$"),
    request: Request = None,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Load the unit
    result = await db.execute(
        select(CurriculumUnit).where(CurriculumUnit.id == uuid.UUID(unit_id))
    )
    unit = result.scalar_one_or_none()
    if unit is None:
        raise HTTPException(status_code=404, detail="Unit not found")

    # Build cache key
    profile_hash = sha256_hex(user.sub)  # simplified; full impl uses competency model hash
    cache_key = sha256_hex(f"{unit_id}:{profile_hash}:{format}")

    # Check cache (Redis)
    cache: CacheService | None = getattr(request.app.state, "cache", None) if request else None
    if cache:
        cached = await cache.get("lessons", cache_key)
        if cached:
            log.info("lesson_cache_hit", unit_id=unit_id, format=format)
            cached["from_cache"] = True
            return LessonResponse(**cached)

    # Check DB for existing content
    db_result = await db.execute(
        select(LessonContent).where(LessonContent.cache_key == cache_key)
    )
    existing = db_result.scalar_one_or_none()
    if existing:
        resp = LessonResponse(
            content_id=str(existing.id),
            unit_id=unit_id,
            format=existing.format,
            body=existing.body,
            quiz=json.loads(existing.quiz_json) if existing.quiz_json else None,
            generated_at=existing.generated_at.isoformat() if existing.generated_at else "",
            from_cache=True,
        )
        if cache:
            await cache.set("lessons", cache_key, resp.model_dump(mode="json"), ttl=TTL_LESSON_CONTENT)
        return resp

    # Generate new content
    content_agent = ContentAgent()
    message = AgentTaskMessage(
        session_id=user.sub,
        agent_name="content",
        task_type="generate_lesson",
        payload={
            "unit_id": unit_id,
            "unit_title": unit.title,
            "difficulty": unit.difficulty,
            "format": format,
            "learner_background": "general learner",
            "learner_goal": "professional development",
            "profile_hash": profile_hash,
            "mode": "mock",
        },
    )
    agent_result = await content_agent.run(message)
    output = agent_result.output

    # Persist to DB
    now = datetime.now(timezone.utc)
    lesson = LessonContent(
        id=uuid.UUID(output["content_id"]),
        unit_id=uuid.UUID(unit_id),
        learner_id=uuid.UUID(user.sub),
        format=format,
        body=output["body"],
        quiz_json=json.dumps(output["quiz"]) if output.get("quiz") else None,
        generated_at=now,
        cache_key=cache_key,
        review_status="pending",
    )
    db.add(lesson)
    await db.flush()

    resp = LessonResponse(
        content_id=output["content_id"],
        unit_id=unit_id,
        format=format,
        body=output["body"],
        quiz=output.get("quiz"),
        generated_at=now.isoformat(),
        from_cache=False,
    )

    # Populate cache
    if cache:
        await cache.set("lessons", cache_key, resp.model_dump(mode="json"), ttl=TTL_LESSON_CONTENT)

    return resp
