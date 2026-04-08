"""
BaseAgent — abstract contract that all ACE specialist agents implement.

Each agent is a stateless worker:
  1. Receives a typed payload via the AgentBus.
  2. Executes logic (usually an LLM call).
  3. Returns a structured AgentResult.

The Orchestrator Agent delegates to specialists through this interface.
"""
from __future__ import annotations

import time
import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

from packages.shared.logging import get_logger
from packages.shared.security import sha256_hex

log = get_logger(__name__)


# ── Shared message types ──────────────────────────────────────────────────────

class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    RETRIED = "retried"


class AgentTaskMessage(BaseModel):
    """Message published to the AgentBus for a specialist agent to consume."""

    task_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    session_id: str
    trace_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    agent_name: str
    task_type: str
    payload: dict[str, Any]
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class AgentResult(BaseModel):
    """Structured result returned by every agent execution."""

    task_id: str
    agent_name: str
    status: TaskStatus = TaskStatus.SUCCESS
    output: dict[str, Any] = Field(default_factory=dict)
    error_message: str | None = None
    latency_ms: float = 0.0
    tokens_used: int = 0
    model_id: str | None = None
    completed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


# ── Base class ────────────────────────────────────────────────────────────────

PayloadT = TypeVar("PayloadT", bound=dict[str, Any])


class BaseAgent(ABC, Generic[PayloadT]):
    """
    Abstract base for all ACE agents.

    Subclasses must implement:
        name       — unique agent identifier (e.g. "intake", "planner")
        execute()  — core business logic
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique agent name used in routing and logging."""
        ...

    @abstractmethod
    async def execute(self, payload: PayloadT, context: AgentTaskMessage) -> dict[str, Any]:
        """
        Run the agent's core logic.

        Args:
            payload:  Agent-specific input data.
            context:  The full task message (session_id, trace_id, etc.).

        Returns:
            A dict that will be placed into AgentResult.output.

        Raises:
            Any exception — caught by run() and converted to a FAILED AgentResult.
        """
        ...

    async def run(self, message: AgentTaskMessage) -> AgentResult:
        """
        Wrapper that handles timing, logging, and error capture.
        Do NOT override this — override execute() instead.
        """
        log.info(
            "agent_start",
            agent=self.name,
            task_id=message.task_id,
            task_type=message.task_type,
            session_id=message.session_id,
            input_hash=sha256_hex(str(message.payload)),
        )

        start = time.perf_counter()
        try:
            output = await self.execute(message.payload, message)
            latency_ms = round((time.perf_counter() - start) * 1000, 2)

            result = AgentResult(
                task_id=message.task_id,
                agent_name=self.name,
                status=TaskStatus.SUCCESS,
                output=output,
                latency_ms=latency_ms,
            )

            log.info(
                "agent_success",
                agent=self.name,
                task_id=message.task_id,
                latency_ms=latency_ms,
                output_hash=sha256_hex(str(output)),
            )
            return result

        except Exception as exc:
            latency_ms = round((time.perf_counter() - start) * 1000, 2)

            log.error(
                "agent_failed",
                agent=self.name,
                task_id=message.task_id,
                error=str(exc),
                latency_ms=latency_ms,
            )

            return AgentResult(
                task_id=message.task_id,
                agent_name=self.name,
                status=TaskStatus.FAILED,
                error_message=str(exc),
                latency_ms=latency_ms,
            )

    def on_error(self, message: AgentTaskMessage, error: Exception) -> None:
        """Optional hook for subclass-specific error handling (e.g. alerting)."""
        pass
