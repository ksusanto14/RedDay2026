"""
Sessions router (US-013, US-014).

Endpoints:
  POST /v1/sessions               — start a new learner session
  GET  /v1/sessions/{session_id}  — retrieve session state
  POST /v1/sessions/{session_id}/messages — send a message within a session
"""
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.middleware.auth import CurrentUser, get_current_user
from packages.agents.orchestrator import OrchestratorAgent, SessionState
from packages.agents.prompt_guard import screen, wrap_user_input
from packages.agents.base import AgentTaskMessage
from packages.db.models.ace_session import AceSession
from packages.db.models.task_ledger import TaskLedgerEntry
from packages.db.session import get_db
from packages.shared.logging import get_logger

log = get_logger(__name__)

router = APIRouter(prefix="/v1/sessions", tags=["sessions"])


# ── Schemas ───────────────────────────────────────────────────────────────────

class CreateSessionRequest(BaseModel):
    goal_description: str = Field(..., min_length=1, max_length=2000)


class CreateSessionResponse(BaseModel):
    session_id: str
    state: str


class SessionResponse(BaseModel):
    session_id: str
    state: str
    created_at: datetime
    last_active_at: datetime | None

    model_config = {"from_attributes": True}


class SessionMessageRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=5000)
    intent: str = ""


class SessionMessageResponse(BaseModel):
    state: str
    delegated_agent: str | None = None
    reasoning: str = ""


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post(
    "",
    response_model=CreateSessionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Start a new learner session",
)
async def create_session(
    body: CreateSessionRequest,
    request: Request,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Screen the goal description for injection
    screening = screen(body.goal_description)
    if not screening.allowed:
        raise HTTPException(status_code=400, detail="Invalid input")

    session = AceSession(
        id=uuid.uuid4(),
        user_id=uuid.UUID(user.sub),
        state=SessionState.INITIAL.value,
        reengagement_email_count=0,
        last_active_at=datetime.now(timezone.utc),
    )
    db.add(session)
    await db.flush()

    log.info("session_created", session_id=str(session.id), user_id=user.sub)

    return CreateSessionResponse(
        session_id=str(session.id),
        state=session.state,
    )


@router.get(
    "/{session_id}",
    response_model=SessionResponse,
    summary="Get session state",
)
async def get_session(
    session_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(AceSession).where(AceSession.id == uuid.UUID(session_id))
    )
    session = result.scalar_one_or_none()
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    return SessionResponse(
        session_id=str(session.id),
        state=session.state,
        created_at=session.created_at,
        last_active_at=session.last_active_at,
    )


@router.post(
    "/{session_id}/messages",
    response_model=SessionMessageResponse,
    summary="Send a message within a session",
)
async def send_message(
    session_id: str,
    body: SessionMessageRequest,
    request: Request,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Screen user input
    screening = screen(body.content)
    if not screening.allowed:
        raise HTTPException(status_code=400, detail="Invalid input")

    # Load session
    result = await db.execute(
        select(AceSession).where(AceSession.id == uuid.UUID(session_id))
    )
    session = result.scalar_one_or_none()
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    # Run orchestrator
    orchestrator = OrchestratorAgent()
    message = AgentTaskMessage(
        session_id=session_id,
        agent_name="orchestrator",
        task_type="handle_message",
        payload={
            "session_state": session.state,
            "user_intent": body.intent,
            "user_content": wrap_user_input(body.content),
            "reasoning_log_json": session.reasoning_log_json,
        },
    )

    agent_result = await orchestrator.run(message)

    # Update session state
    output = agent_result.output
    new_state = output.get("new_state", session.state)
    session.state = new_state
    session.reasoning_log_json = output.get("reasoning_log_json")
    session.last_active_at = datetime.now(timezone.utc)
    await db.flush()

    return SessionMessageResponse(
        state=new_state,
        delegated_agent=output.get("delegated_agent"),
        reasoning=output.get("reasoning", ""),
    )
