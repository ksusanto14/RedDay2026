"""
Orchestrator Agent (US-013) — the session lifecycle manager.

Owns the session state machine, delegates tasks to specialist agents,
aggregates results, and persists state via checkpoints.

State machine (spec §6.3):
  INITIAL → ONBOARDING → PLANNING → ACTIVE
                                      │
                          ┌───────────┼───────────┐
                      LESSON_IN   QUIZ_IN    REMEDIATION
                      PROGRESS    PROGRESS   IN_PROGRESS
                          └───────────┼───────────┘
                                      │
                                 UNIT_COMPLETE
                                      │
                             ┌────────┴────────┐
                         MORE_UNITS         CURRICULUM
                         REMAINING           COMPLETE
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

from packages.agents.base import AgentTaskMessage, BaseAgent
from packages.shared.logging import get_logger

log = get_logger(__name__)


# ── Session States ────────────────────────────────────────────────────────────

class SessionState(str, Enum):
    INITIAL = "INITIAL"
    ONBOARDING = "ONBOARDING"
    PLANNING = "PLANNING"
    ACTIVE = "ACTIVE"
    LESSON_IN_PROGRESS = "LESSON_IN_PROGRESS"
    QUIZ_IN_PROGRESS = "QUIZ_IN_PROGRESS"
    REMEDIATION_IN_PROGRESS = "REMEDIATION_IN_PROGRESS"
    UNIT_COMPLETE = "UNIT_COMPLETE"
    CURRICULUM_COMPLETE = "CURRICULUM_COMPLETE"


# ── Allowed state transitions ─────────────────────────────────────────────────

VALID_TRANSITIONS: dict[SessionState, set[SessionState]] = {
    SessionState.INITIAL: {SessionState.ONBOARDING},
    SessionState.ONBOARDING: {SessionState.PLANNING},
    SessionState.PLANNING: {SessionState.ACTIVE},
    SessionState.ACTIVE: {
        SessionState.LESSON_IN_PROGRESS,
        SessionState.CURRICULUM_COMPLETE,
    },
    SessionState.LESSON_IN_PROGRESS: {
        SessionState.QUIZ_IN_PROGRESS,
        SessionState.ACTIVE,  # lesson abandoned / skipped
    },
    SessionState.QUIZ_IN_PROGRESS: {
        SessionState.UNIT_COMPLETE,
        SessionState.REMEDIATION_IN_PROGRESS,
    },
    SessionState.REMEDIATION_IN_PROGRESS: {
        SessionState.QUIZ_IN_PROGRESS,
        SessionState.UNIT_COMPLETE,
    },
    SessionState.UNIT_COMPLETE: {
        SessionState.ACTIVE,              # more units remaining
        SessionState.CURRICULUM_COMPLETE,  # all units done
    },
    SessionState.CURRICULUM_COMPLETE: set(),  # terminal
}


class InvalidTransitionError(Exception):
    """Raised when an invalid state transition is attempted."""
    def __init__(self, current: SessionState, target: SessionState):
        self.current = current
        self.target = target
        super().__init__(
            f"Invalid transition: {current.value} → {target.value}. "
            f"Allowed: {[s.value for s in VALID_TRANSITIONS.get(current, set())]}"
        )


# ── Reasoning log entry ──────────────────────────────────────────────────────

class ReasoningEntry(BaseModel):
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    agent: str
    from_state: str
    to_state: str
    reasoning: str


# ── Session Manager ───────────────────────────────────────────────────────────

class SessionManager:
    """
    Manages session state transitions with validation and logging.
    Operates on an in-memory session dict — persistence is handled by the caller.
    """

    def __init__(
        self,
        session_id: str,
        initial_state: SessionState = SessionState.INITIAL,
    ) -> None:
        self.session_id = session_id
        self._state = initial_state
        self._reasoning_log: list[ReasoningEntry] = []

    @property
    def state(self) -> SessionState:
        return self._state

    @property
    def reasoning_log(self) -> list[ReasoningEntry]:
        return list(self._reasoning_log)

    def transition(
        self,
        target: SessionState,
        agent: str = "orchestrator",
        reasoning: str = "",
    ) -> None:
        """
        Transition to a new state. Raises InvalidTransitionError if not allowed.
        """
        allowed = VALID_TRANSITIONS.get(self._state, set())
        if target not in allowed:
            raise InvalidTransitionError(self._state, target)

        entry = ReasoningEntry(
            agent=agent,
            from_state=self._state.value,
            to_state=target.value,
            reasoning=reasoning,
        )
        self._reasoning_log.append(entry)

        log.info(
            "session_transition",
            session_id=self.session_id,
            from_state=self._state.value,
            to_state=target.value,
            agent=agent,
        )

        self._state = target

    def can_transition_to(self, target: SessionState) -> bool:
        """Check if a transition is valid without performing it."""
        return target in VALID_TRANSITIONS.get(self._state, set())

    def get_reasoning_log_json(self) -> str:
        """Serialize the reasoning log to JSON for DB persistence."""
        return json.dumps(
            [e.model_dump(mode="json") for e in self._reasoning_log],
            default=str,
        )

    @classmethod
    def from_db(
        cls,
        session_id: str,
        state: str,
        reasoning_log_json: str | None = None,
    ) -> "SessionManager":
        """Restore a SessionManager from DB-persisted state."""
        manager = cls(session_id, SessionState(state))
        if reasoning_log_json:
            entries = json.loads(reasoning_log_json)
            manager._reasoning_log = [ReasoningEntry(**e) for e in entries]
        return manager


# ── Orchestrator Agent ────────────────────────────────────────────────────────

class OrchestratorAgent(BaseAgent[dict[str, Any]]):
    """
    Entry point for every learner session.
    Routes user intents to the appropriate state transitions and specialist agents.
    """

    @property
    def name(self) -> str:
        return "orchestrator"

    async def execute(
        self, payload: dict[str, Any], context: AgentTaskMessage
    ) -> dict[str, Any]:
        """
        Handle a user message within a session.

        Expected payload keys:
          - session_state: current SessionState value
          - user_intent: what the user wants ("start_onboarding", "request_lesson", etc.)
          - reasoning_log_json: serialized log (optional)

        Returns:
          - new_state: the state after processing
          - delegated_agent: which specialist to invoke (or null)
          - reasoning: why this transition was chosen
        """
        current_state = SessionState(payload.get("session_state", "INITIAL"))
        user_intent = payload.get("user_intent", "")
        reasoning_json = payload.get("reasoning_log_json")

        manager = SessionManager.from_db(
            session_id=context.session_id,
            state=current_state.value,
            reasoning_log_json=reasoning_json,
        )

        # ── Intent → transition + delegation mapping ──────────────────────────
        new_state, delegated_agent, reasoning = self._resolve_intent(
            manager, user_intent
        )

        if new_state and manager.can_transition_to(new_state):
            manager.transition(new_state, agent=self.name, reasoning=reasoning)

        return {
            "new_state": manager.state.value,
            "delegated_agent": delegated_agent,
            "reasoning": reasoning,
            "reasoning_log_json": manager.get_reasoning_log_json(),
        }

    def _resolve_intent(
        self,
        manager: SessionManager,
        intent: str,
    ) -> tuple[SessionState | None, str | None, str]:
        """Map user intent + current state to (target_state, agent, reason)."""
        state = manager.state

        if state == SessionState.INITIAL and intent == "start_onboarding":
            return (
                SessionState.ONBOARDING,
                "intake",
                "User initiated onboarding — delegating to Intake Agent",
            )

        if state == SessionState.ONBOARDING and intent == "onboarding_complete":
            return (
                SessionState.PLANNING,
                "planner",
                "Onboarding complete — delegating to Planner Agent for curriculum generation",
            )

        if state == SessionState.PLANNING and intent == "plan_approved":
            return (
                SessionState.ACTIVE,
                None,
                "Learner approved curriculum plan — session is now active",
            )

        if state == SessionState.ACTIVE and intent == "request_lesson":
            return (
                SessionState.LESSON_IN_PROGRESS,
                "content",
                "Learner requested lesson — delegating to Content Agent",
            )

        if state == SessionState.LESSON_IN_PROGRESS and intent == "start_quiz":
            return (
                SessionState.QUIZ_IN_PROGRESS,
                "assessor",
                "Lesson complete — serving quiz via Assessor Agent",
            )

        if state == SessionState.QUIZ_IN_PROGRESS and intent == "quiz_passed":
            return (
                SessionState.UNIT_COMPLETE,
                "adaptor",
                "Quiz passed — unit complete, invoking Adaptor Agent for plan review",
            )

        if state == SessionState.QUIZ_IN_PROGRESS and intent == "quiz_failed":
            return (
                SessionState.REMEDIATION_IN_PROGRESS,
                "content",
                "Quiz score below threshold — generating remediation lesson",
            )

        if state == SessionState.REMEDIATION_IN_PROGRESS and intent == "retry_quiz":
            return (
                SessionState.QUIZ_IN_PROGRESS,
                "assessor",
                "Remediation complete — re-assessment via Assessor Agent",
            )

        if state == SessionState.UNIT_COMPLETE and intent == "next_unit":
            return (
                SessionState.ACTIVE,
                None,
                "Moving to next unit in curriculum",
            )

        if state == SessionState.UNIT_COMPLETE and intent == "curriculum_done":
            return (
                SessionState.CURRICULUM_COMPLETE,
                None,
                "All units completed — curriculum finished",
            )

        # No matching transition
        log.warning(
            "unresolved_intent",
            state=state.value,
            intent=intent,
            session_id=manager.session_id,
        )
        return (None, None, f"No action for intent '{intent}' in state {state.value}")
