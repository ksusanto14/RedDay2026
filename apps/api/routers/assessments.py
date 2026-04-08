"""
Assessments router (US-034, US-037).

Endpoints:
  POST /v1/assessments        — submit a quiz answer
  GET  /v1/assessments/{id}   — get assessment result
"""
import json
import uuid
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.middleware.auth import CurrentUser, get_current_user
from packages.db.models.assessment import AssessmentResult
from packages.db.models.lesson import LessonContent
from packages.db.session import get_db
from packages.shared.logging import get_logger

log = get_logger(__name__)
router = APIRouter(prefix="/v1/assessments", tags=["assessments"])


# ── Schemas ───────────────────────────────────────────────────────────────────

class QuizAnswer(BaseModel):
    question_id: str
    selected_answer: str


class SubmitAssessmentRequest(BaseModel):
    content_id: str
    unit_id: str
    answers: list[QuizAnswer]
    time_spent_seconds: int = Field(0, ge=0)


class NextAction(BaseModel):
    type: Literal["NEXT_UNIT", "REMEDIATION", "CURRICULUM_COMPLETE"]
    unit_id: str | None = None


class AssessmentResponse(BaseModel):
    assessment_id: str
    score: float
    passed: bool
    feedback: str
    next_action: NextAction


class AssessmentDetailResponse(BaseModel):
    assessment_id: str
    score: float
    passed: bool
    feedback: str
    attempt_number: int
    hints_used: int
    time_spent_seconds: int
    submitted_at: str


# ── Grading logic ─────────────────────────────────────────────────────────────

def grade_quiz(
    answers: list[QuizAnswer],
    quiz_data: dict,
    mastery_threshold: float = 0.7,
) -> tuple[float, bool, str, list[dict]]:
    """
    Grade a multiple-choice quiz submission.
    Returns (score, passed, feedback, per_question_results).
    """
    questions = quiz_data.get("questions", [])
    if not questions:
        return 1.0, True, "No questions to grade.", []

    question_map = {q["id"]: q for q in questions}
    correct = 0
    total = len(questions)
    results = []

    for answer in answers:
        q = question_map.get(answer.question_id)
        if q is None:
            continue
        is_correct = answer.selected_answer == q["correct_answer"]
        if is_correct:
            correct += 1
        results.append({
            "question_id": answer.question_id,
            "correct": is_correct,
            "explanation": q.get("explanation", ""),
        })

    score = correct / total if total > 0 else 0.0
    passed = score >= mastery_threshold

    if passed:
        if score == 1.0:
            feedback = "Perfect score! You've mastered this topic."
        else:
            feedback = f"Great work! You scored {score:.0%} — above the {mastery_threshold:.0%} mastery threshold."
    else:
        wrong = total - correct
        feedback = (
            f"You scored {score:.0%}, below the {mastery_threshold:.0%} threshold. "
            f"Review the {wrong} question{'s' if wrong > 1 else ''} you missed before moving on."
        )

    return score, passed, feedback, results


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post(
    "",
    response_model=AssessmentResponse,
    status_code=status.HTTP_200_OK,
    summary="Submit a quiz or exercise answer",
)
async def submit_assessment(
    body: SubmitAssessmentRequest,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Load the lesson content to get the quiz
    result = await db.execute(
        select(LessonContent).where(LessonContent.id == uuid.UUID(body.content_id))
    )
    content = result.scalar_one_or_none()
    if content is None:
        raise HTTPException(status_code=404, detail="Content not found")

    quiz_data = json.loads(content.quiz_json) if content.quiz_json else {}
    if not quiz_data:
        raise HTTPException(status_code=400, detail="No quiz associated with this content")

    # Grade
    from apps.api.config import get_settings
    settings = get_settings()
    score, passed, feedback, _details = grade_quiz(
        body.answers, quiz_data, mastery_threshold=settings.mastery_threshold
    )

    # Count previous attempts
    prev_result = await db.execute(
        select(AssessmentResult)
        .where(AssessmentResult.learner_id == uuid.UUID(user.sub))
        .where(AssessmentResult.unit_id == uuid.UUID(body.unit_id))
    )
    prev_attempts = len(prev_result.scalars().all())

    # Persist
    assessment = AssessmentResult(
        id=uuid.uuid4(),
        learner_id=uuid.UUID(user.sub),
        unit_id=uuid.UUID(body.unit_id),
        content_id=uuid.UUID(body.content_id),
        score=score,
        passed=passed,
        feedback=feedback,
        attempt_number=prev_attempts + 1,
        hints_used=0,
        time_spent_seconds=body.time_spent_seconds,
        submitted_at=datetime.now(timezone.utc),
        assessment_type="quiz",
    )
    db.add(assessment)
    await db.flush()

    # Determine next action
    if passed:
        next_action = NextAction(type="NEXT_UNIT")
    else:
        from apps.api.config import get_settings
        settings = get_settings()
        if prev_attempts + 1 >= settings.max_remediation_loops:
            next_action = NextAction(type="NEXT_UNIT")  # escalate after max attempts
        else:
            next_action = NextAction(type="REMEDIATION", unit_id=body.unit_id)

    log.info(
        "assessment_submitted",
        assessment_id=str(assessment.id),
        score=score,
        passed=passed,
        attempt=prev_attempts + 1,
        next_action=next_action.type,
    )

    return AssessmentResponse(
        assessment_id=str(assessment.id),
        score=score,
        passed=passed,
        feedback=feedback,
        next_action=next_action,
    )


@router.get(
    "/{assessment_id}",
    response_model=AssessmentDetailResponse,
    summary="Get assessment result details",
)
async def get_assessment(
    assessment_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(AssessmentResult).where(AssessmentResult.id == uuid.UUID(assessment_id))
    )
    assessment = result.scalar_one_or_none()
    if assessment is None:
        raise HTTPException(status_code=404, detail="Assessment not found")

    return AssessmentDetailResponse(
        assessment_id=str(assessment.id),
        score=assessment.score,
        passed=assessment.passed,
        feedback=assessment.feedback,
        attempt_number=assessment.attempt_number,
        hints_used=assessment.hints_used,
        time_spent_seconds=assessment.time_spent_seconds,
        submitted_at=assessment.submitted_at.isoformat(),
    )
