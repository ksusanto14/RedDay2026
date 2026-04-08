"""
Tests for BaseAgent and InMemoryBus (US-012 stubs).

Sprint 1 acceptance criteria:
  - BaseAgent subclasses can execute and return AgentResult
  - AgentResult captures success and failure correctly
  - InMemoryBus delivers messages to registered handlers
  - Dead-letter queue captures undeliverable messages
"""
import pytest
from typing import Any

from packages.agents.base import AgentResult, AgentTaskMessage, BaseAgent, TaskStatus
from packages.agents.bus import InMemoryBus


class EchoAgent(BaseAgent[dict[str, Any]]):
    """Minimal agent for testing — echoes the payload back."""

    @property
    def name(self) -> str:
        return "echo"

    async def execute(self, payload: dict[str, Any], context: AgentTaskMessage) -> dict[str, Any]:
        return {"echoed": payload}


class FailingAgent(BaseAgent[dict[str, Any]]):
    """Agent that always raises an error."""

    @property
    def name(self) -> str:
        return "failing"

    async def execute(self, payload: dict[str, Any], context: AgentTaskMessage) -> dict[str, Any]:
        raise ValueError("Intentional failure for testing")


def _make_message(agent_name: str = "echo", payload: dict | None = None) -> AgentTaskMessage:
    return AgentTaskMessage(
        session_id="test-session-001",
        agent_name=agent_name,
        task_type="test",
        payload=payload or {"key": "value"},
    )


# ── BaseAgent tests ──────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_agent_success() -> None:
    agent = EchoAgent()
    msg = _make_message()
    result = await agent.run(msg)

    assert result.status == TaskStatus.SUCCESS
    assert result.agent_name == "echo"
    assert result.output == {"echoed": {"key": "value"}}
    assert result.latency_ms >= 0
    assert result.error_message is None


@pytest.mark.asyncio
async def test_agent_failure_captured() -> None:
    agent = FailingAgent()
    msg = _make_message(agent_name="failing")
    result = await agent.run(msg)

    assert result.status == TaskStatus.FAILED
    assert result.agent_name == "failing"
    assert "Intentional failure" in (result.error_message or "")
    assert result.latency_ms >= 0


@pytest.mark.asyncio
async def test_agent_result_has_task_id() -> None:
    agent = EchoAgent()
    msg = _make_message()
    result = await agent.run(msg)

    assert result.task_id == msg.task_id


# ── InMemoryBus tests ────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_bus_publish_and_consume() -> None:
    bus = InMemoryBus()
    agent = EchoAgent()
    bus.register("echo", agent.run)

    msg = _make_message()
    result = await bus.publish(msg)

    assert result is not None
    assert result.status == TaskStatus.SUCCESS
    assert result.output == {"echoed": {"key": "value"}}
    assert len(bus.published_messages) == 1


@pytest.mark.asyncio
async def test_bus_dead_letter_on_no_handler() -> None:
    bus = InMemoryBus()
    msg = _make_message(agent_name="unknown_agent")

    result = await bus.publish(msg)
    assert result is None
    assert len(bus.dead_letters) == 1
    assert bus.dead_letters[0].agent_name == "unknown_agent"


@pytest.mark.asyncio
async def test_bus_clear_resets_state() -> None:
    bus = InMemoryBus()
    agent = EchoAgent()
    bus.register("echo", agent.run)

    await bus.publish(_make_message())
    assert len(bus.published_messages) == 1

    bus.clear()
    assert len(bus.published_messages) == 0
    assert len(bus.dead_letters) == 0
