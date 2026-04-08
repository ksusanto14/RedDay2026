"""
Tests for Orchestrator Agent and session state machine (US-013).

Covers:
  - Valid state transitions through the full lifecycle
  - Invalid state transitions raise InvalidTransitionError
  - ReasoningLog captures transitions
  - SessionManager serialization/deserialization
  - OrchestratorAgent intent resolution
"""
import pytest

from packages.agents.base import AgentTaskMessage
from packages.agents.orchestrator import (
    InvalidTransitionError,
    OrchestratorAgent,
    SessionManager,
    SessionState,
)


# ── SessionManager unit tests ─────────────────────────────────────────────────

def test_initial_state() -> None:
    mgr = SessionManager("s1")
    assert mgr.state == SessionState.INITIAL


def test_valid_transition() -> None:
    mgr = SessionManager("s1")
    mgr.transition(SessionState.ONBOARDING, reasoning="User started")
    assert mgr.state == SessionState.ONBOARDING


def test_invalid_transition_raises() -> None:
    mgr = SessionManager("s1")
    with pytest.raises(InvalidTransitionError):
        mgr.transition(SessionState.ACTIVE)  # INITIAL → ACTIVE is not allowed


def test_full_happy_path_lifecycle() -> None:
    mgr = SessionManager("s1")
    mgr.transition(SessionState.ONBOARDING)
    mgr.transition(SessionState.PLANNING)
    mgr.transition(SessionState.ACTIVE)
    mgr.transition(SessionState.LESSON_IN_PROGRESS)
    mgr.transition(SessionState.QUIZ_IN_PROGRESS)
    mgr.transition(SessionState.UNIT_COMPLETE)
    mgr.transition(SessionState.CURRICULUM_COMPLETE)
    assert mgr.state == SessionState.CURRICULUM_COMPLETE


def test_remediation_loop() -> None:
    mgr = SessionManager("s1")
    mgr.transition(SessionState.ONBOARDING)
    mgr.transition(SessionState.PLANNING)
    mgr.transition(SessionState.ACTIVE)
    mgr.transition(SessionState.LESSON_IN_PROGRESS)
    mgr.transition(SessionState.QUIZ_IN_PROGRESS)
    # Fail quiz → remediation
    mgr.transition(SessionState.REMEDIATION_IN_PROGRESS)
    # Retry quiz
    mgr.transition(SessionState.QUIZ_IN_PROGRESS)
    # Pass this time
    mgr.transition(SessionState.UNIT_COMPLETE)
    assert mgr.state == SessionState.UNIT_COMPLETE


def test_reasoning_log_recorded() -> None:
    mgr = SessionManager("s1")
    mgr.transition(SessionState.ONBOARDING, agent="orchestrator", reasoning="User started onboarding")
    log = mgr.reasoning_log
    assert len(log) == 1
    assert log[0].from_state == "INITIAL"
    assert log[0].to_state == "ONBOARDING"
    assert log[0].reasoning == "User started onboarding"


def test_can_transition_to() -> None:
    mgr = SessionManager("s1")
    assert mgr.can_transition_to(SessionState.ONBOARDING) is True
    assert mgr.can_transition_to(SessionState.ACTIVE) is False


def test_curriculum_complete_is_terminal() -> None:
    mgr = SessionManager("s1")
    mgr.transition(SessionState.ONBOARDING)
    mgr.transition(SessionState.PLANNING)
    mgr.transition(SessionState.ACTIVE)
    mgr.transition(SessionState.CURRICULUM_COMPLETE)
    # No transitions allowed from terminal state
    assert mgr.can_transition_to(SessionState.ACTIVE) is False
    with pytest.raises(InvalidTransitionError):
        mgr.transition(SessionState.ACTIVE)


def test_serialization_roundtrip() -> None:
    mgr = SessionManager("s1")
    mgr.transition(SessionState.ONBOARDING, reasoning="Test")
    mgr.transition(SessionState.PLANNING, reasoning="Planning")

    json_log = mgr.get_reasoning_log_json()
    restored = SessionManager.from_db("s1", "PLANNING", json_log)

    assert restored.state == SessionState.PLANNING
    assert len(restored.reasoning_log) == 2


# ── OrchestratorAgent tests ──────────────────────────────────────────────────

def _msg(intent: str, state: str = "INITIAL") -> AgentTaskMessage:
    return AgentTaskMessage(
        session_id="test-session",
        agent_name="orchestrator",
        task_type="handle_message",
        payload={
            "session_state": state,
            "user_intent": intent,
        },
    )


@pytest.mark.asyncio
async def test_orchestrator_start_onboarding() -> None:
    agent = OrchestratorAgent()
    result = await agent.run(_msg("start_onboarding", "INITIAL"))
    assert result.output["new_state"] == "ONBOARDING"
    assert result.output["delegated_agent"] == "intake"


@pytest.mark.asyncio
async def test_orchestrator_onboarding_to_planning() -> None:
    agent = OrchestratorAgent()
    result = await agent.run(_msg("onboarding_complete", "ONBOARDING"))
    assert result.output["new_state"] == "PLANNING"
    assert result.output["delegated_agent"] == "planner"


@pytest.mark.asyncio
async def test_orchestrator_plan_approved() -> None:
    agent = OrchestratorAgent()
    result = await agent.run(_msg("plan_approved", "PLANNING"))
    assert result.output["new_state"] == "ACTIVE"


@pytest.mark.asyncio
async def test_orchestrator_request_lesson() -> None:
    agent = OrchestratorAgent()
    result = await agent.run(_msg("request_lesson", "ACTIVE"))
    assert result.output["new_state"] == "LESSON_IN_PROGRESS"
    assert result.output["delegated_agent"] == "content"


@pytest.mark.asyncio
async def test_orchestrator_quiz_failed_triggers_remediation() -> None:
    agent = OrchestratorAgent()
    result = await agent.run(_msg("quiz_failed", "QUIZ_IN_PROGRESS"))
    assert result.output["new_state"] == "REMEDIATION_IN_PROGRESS"


@pytest.mark.asyncio
async def test_orchestrator_unknown_intent_noop() -> None:
    agent = OrchestratorAgent()
    result = await agent.run(_msg("gibberish", "ACTIVE"))
    # State should stay as ACTIVE (no valid transition)
    assert result.output["new_state"] == "ACTIVE"
