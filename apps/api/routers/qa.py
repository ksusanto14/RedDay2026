"""
Interactive Q&A router (US-033).

Endpoints:
  POST /v1/lessons/{unit_id}/qa  — ask a question about a lesson
"""
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.middleware.auth import CurrentUser, get_current_user
from packages.agents.prompt_guard import screen, wrap_user_input
from packages.db.session import get_db
from packages.shared.logging import get_logger

log = get_logger(__name__)
router = APIRouter(prefix="/v1/lessons", tags=["qa"])


class QARequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)


class QAResponse(BaseModel):
    answer: str
    in_scope: bool = True


@router.post(
    "/{unit_id}/qa",
    response_model=QAResponse,
    summary="Ask a question about a lesson",
)
async def ask_question(
    unit_id: str,
    body: QARequest,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Screen for injection
    screening = screen(body.question)
    if not screening.allowed:
        raise HTTPException(status_code=400, detail="Invalid input")

    # Mock Q&A response (live mode would call Content Agent with lesson context)
    question_lower = body.question.lower()

    # Simple out-of-scope detection
    off_topic_keywords = ["weather", "sports", "politics", "movie", "restaurant"]
    is_off_topic = any(kw in question_lower for kw in off_topic_keywords)

    if is_off_topic:
        return QAResponse(
            answer="That's an interesting question, but it's outside the scope of this lesson. "
                   "Let's stay focused on the current topic — feel free to ask about the concepts covered here!",
            in_scope=False,
        )

    # Generate contextual answer (mock)
    answer = (
        f"Great question! In the context of this unit, the key thing to understand is that "
        f"the concepts build on each other. The answer relates to the fundamental principles "
        f"we covered earlier in the lesson. Let me know if you'd like me to explain further "
        f"or provide a specific example."
    )

    log.info("qa_answered", unit_id=unit_id, in_scope=True)
    return QAResponse(answer=answer, in_scope=True)
