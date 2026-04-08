"""
Instructor Portal router (US-045, US-046, US-047, US-048).

Endpoints:
  POST  /v1/instructors/syllabi                  — upload a syllabus
  GET   /v1/instructors/{id}/review-queue         — get pending review items
  PATCH /v1/instructors/review/{itemId}           — approve/reject/edit review item
  PATCH /v1/curriculum/units/{unitId}/lock        — lock/unlock a unit
"""
import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.middleware.auth import CurrentUser, get_current_user, require_role
from packages.db.models.curriculum import CurriculumUnit
from packages.db.models.lesson import LessonContent
from packages.db.session import get_db
from packages.shared.logging import get_logger

log = get_logger(__name__)
router = APIRouter(prefix="/v1/instructors", tags=["instructor"])


# ── Schemas ───────────────────────────────────────────────────────────────────

class SyllabusUploadRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    content: str = Field(..., min_length=10, max_length=100_000)
    domain: str = "software_engineering"


class SyllabusResponse(BaseModel):
    syllabus_id: str
    title: str
    topics_extracted: list[str]
    message: str


class ReviewItem(BaseModel):
    item_id: str
    item_type: str  # lesson | diff | assessment
    unit_title: str
    status: str  # pending | approved | rejected
    created_at: str


class ReviewQueueResponse(BaseModel):
    items: list[ReviewItem]
    total: int


class ReviewActionRequest(BaseModel):
    action: str = Field(..., pattern="^(approve|reject|edit)$")
    edited_content: str | None = None


class ReviewActionResponse(BaseModel):
    item_id: str
    status: str
    message: str


class UnitLockRequest(BaseModel):
    instructor_locked: bool


class UnitLockResponse(BaseModel):
    unit_id: str
    instructor_locked: bool
    message: str


# ── Syllabus Upload ──────────────────────────────────────────────────────────

@router.post(
    "/syllabi",
    response_model=SyllabusResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a syllabus as curriculum seed",
)
async def upload_syllabus(
    body: SyllabusUploadRequest,
    user: CurrentUser = Depends(require_role("instructor", "admin")),
    db: AsyncSession = Depends(get_db),
):
    # Parse topics from syllabus content (mock extraction)
    lines = body.content.split("\n")
    topics = []
    for line in lines:
        line = line.strip()
        if line and (line.startswith("-") or line.startswith("*") or line[0].isdigit()):
            topic = line.lstrip("-*0123456789.) ").strip()
            if len(topic) > 3:
                topics.append(topic)

    if not topics:
        # Fallback: split by sentences
        topics = [s.strip() for s in body.content.split(".") if len(s.strip()) > 10][:20]

    syllabus_id = str(uuid.uuid4())
    log.info("syllabus_uploaded", syllabus_id=syllabus_id, topics=len(topics), domain=body.domain)

    return SyllabusResponse(
        syllabus_id=syllabus_id,
        title=body.title,
        topics_extracted=topics[:30],
        message=f"Extracted {len(topics)} topics from '{body.title}'. Ready for curriculum seeding.",
    )


# ── Review Queue ──────────────────────────────────────────────────────────────

@router.get(
    "/{instructor_id}/review-queue",
    response_model=ReviewQueueResponse,
    summary="Get pending review items",
)
async def get_review_queue(
    instructor_id: str,
    user: CurrentUser = Depends(require_role("instructor", "admin")),
    db: AsyncSession = Depends(get_db),
):
    # Fetch pending lesson content (review_status = "pending")
    result = await db.execute(
        select(LessonContent)
        .where(LessonContent.review_status == "pending")
        .order_by(LessonContent.generated_at)
        .limit(50)
    )
    lessons = result.scalars().all()

    items = []
    for lesson in lessons:
        # Look up the unit title
        unit_result = await db.execute(
            select(CurriculumUnit).where(CurriculumUnit.id == lesson.unit_id)
        )
        unit = unit_result.scalar_one_or_none()
        items.append(ReviewItem(
            item_id=str(lesson.id),
            item_type="lesson",
            unit_title=unit.title if unit else "Unknown Unit",
            status=lesson.review_status,
            created_at=lesson.generated_at.isoformat() if lesson.generated_at else "",
        ))

    return ReviewQueueResponse(items=items, total=len(items))


@router.patch(
    "/review/{item_id}",
    response_model=ReviewActionResponse,
    summary="Approve, reject, or edit a review item",
)
async def review_action(
    item_id: str,
    body: ReviewActionRequest,
    user: CurrentUser = Depends(require_role("instructor", "admin")),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(LessonContent).where(LessonContent.id == uuid.UUID(item_id))
    )
    lesson = result.scalar_one_or_none()
    if lesson is None:
        raise HTTPException(status_code=404, detail="Review item not found")

    if body.action == "approve":
        lesson.review_status = "approved"
        message = "Content approved and published"
    elif body.action == "reject":
        lesson.review_status = "rejected"
        message = "Content rejected — will be regenerated"
    elif body.action == "edit":
        if body.edited_content:
            lesson.body = body.edited_content
        lesson.review_status = "approved"
        message = "Content edited and approved"
    else:
        raise HTTPException(status_code=400, detail="Invalid action")

    await db.flush()
    log.info("review_action", item_id=item_id, action=body.action, reviewer=user.sub)

    return ReviewActionResponse(item_id=item_id, status=lesson.review_status, message=message)


# ── Unit Lock/Unlock ──────────────────────────────────────────────────────────

@router.patch(
    "/units/{unit_id}/lock",
    response_model=UnitLockResponse,
    summary="Lock or unlock a curriculum unit",
)
async def toggle_unit_lock(
    unit_id: str,
    body: UnitLockRequest,
    user: CurrentUser = Depends(require_role("instructor", "admin")),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(CurriculumUnit).where(CurriculumUnit.id == uuid.UUID(unit_id))
    )
    unit = result.scalar_one_or_none()
    if unit is None:
        raise HTTPException(status_code=404, detail="Unit not found")

    unit.instructor_locked = body.instructor_locked
    await db.flush()

    action = "locked" if body.instructor_locked else "unlocked"
    log.info("unit_lock_toggled", unit_id=unit_id, locked=body.instructor_locked)

    return UnitLockResponse(
        unit_id=unit_id,
        instructor_locked=body.instructor_locked,
        message=f"Unit '{unit.title}' {action}",
    )
