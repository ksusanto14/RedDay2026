"""
Tests for RetryRunner and CircuitBreaker (US-015).
"""
import pytest
from typing import Any

from packages.agents.base import AgentResult, AgentTaskMessage, BaseAgent, TaskStatus
from packages.agents.retry import CircuitBreaker, RetryRunner


# ── Test agents ───────────────────────────────────────────────────────────────

class CountingAgent(BaseAgent[dict[str, Any]]):
    """Agent that fails N times then succeeds."""

    def __init__(self, fail_count: int = 0):
        self._fail_count = fail_count
        self._call_count = 0

    @property
    def name(self) -> str:
        return "counting"

    async def execute(self, payload: dict[str, Any], context: AgentTaskMessage) -> dict[str, Any]:
        self._call_count += 1
        if self._call_count <= self._fail_count:
            raise RuntimeError(f"Failure #{self._call_count}")
        return {"call_count": self._call_count}


class AlwaysFailAgent(BaseAgent[dict[str, Any]]):
    @property
    def name(self) -> str:
        return "always_fail"

    async def execute(self, payload: dict[str, Any], context: AgentTaskMessage) -> dict[str, Any]:
        raise RuntimeError("Permanent failure")


def _msg() -> AgentTaskMessage:
    return AgentTaskMessage(
        session_id="test",
        agent_name="test",
        task_type="test",
        payload={},
    )


# ── RetryRunner tests ─────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_retry_succeeds_first_try() -> None:
    runner = RetryRunner(max_retries=2, base_delay=0.01)
    agent = CountingAgent(fail_count=0)
    result = await runner.run(agent, _msg())
    assert result.status == TaskStatus.SUCCESS
    assert agent._call_count == 1


@pytest.mark.asyncio
async def test_retry_succeeds_after_failures() -> None:
    runner = RetryRunner(max_retries=2, base_delay=0.01)
    agent = CountingAgent(fail_count=2)  # fails twice, succeeds on 3rd
    result = await runner.run(agent, _msg())
    assert result.status == TaskStatus.SUCCESS
    assert agent._call_count == 3


@pytest.mark.asyncio
async def test_retry_exhausted_returns_failure() -> None:
    runner = RetryRunner(max_retries=2, base_delay=0.01)
    agent = AlwaysFailAgent()
    result = await runner.run(agent, _msg())
    assert result.status == TaskStatus.FAILED
    assert "Permanent failure" in (result.error_message or "")


@pytest.mark.asyncio
async def test_retry_respects_max_retries() -> None:
    runner = RetryRunner(max_retries=1, base_delay=0.01)
    agent = CountingAgent(fail_count=5)
    result = await runner.run(agent, _msg())
    assert result.status == TaskStatus.FAILED
    # 1 initial + 1 retry = 2 calls
    assert agent._call_count == 2


# ── CircuitBreaker tests ──────────────────────────────────────────────────────

def test_circuit_starts_closed() -> None:
    cb = CircuitBreaker(failure_threshold=3)
    assert cb.state == "CLOSED"
    assert cb.allow_request() is True


def test_circuit_opens_after_threshold() -> None:
    cb = CircuitBreaker(failure_threshold=3)
    cb.record_failure()
    cb.record_failure()
    cb.record_failure()
    assert cb.state == "OPEN"
    assert cb.allow_request() is False


def test_circuit_resets_on_success() -> None:
    cb = CircuitBreaker(failure_threshold=3)
    cb.record_failure()
    cb.record_failure()
    cb.record_success()
    assert cb.state == "CLOSED"
    assert cb.allow_request() is True


def test_circuit_half_open_after_recovery_timeout() -> None:
    cb = CircuitBreaker(failure_threshold=1, recovery_timeout=0.0)  # immediate recovery
    cb.record_failure()
    assert cb.state == "HALF_OPEN"  # recovery_timeout=0 means immediate
    assert cb.allow_request() is True


def test_circuit_force_reset() -> None:
    cb = CircuitBreaker(failure_threshold=1)
    cb.record_failure()
    assert cb.state == "OPEN"
    cb.reset()
    assert cb.state == "CLOSED"
