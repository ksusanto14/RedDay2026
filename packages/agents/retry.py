"""
Agent retry and circuit breaker (US-015).

Provides:
  - RetryRunner: wraps agent execution with exponential backoff (max 2 retries)
  - CircuitBreaker: opens after N failures in a window, preventing cascade failures
"""
from __future__ import annotations

import asyncio
import time
from typing import Any

from packages.agents.base import AgentResult, AgentTaskMessage, BaseAgent, TaskStatus
from packages.shared.logging import get_logger

log = get_logger(__name__)


class RetryRunner:
    """
    Execute an agent with exponential backoff retry on failure.

    Usage:
        runner = RetryRunner(max_retries=2, base_delay=1.0)
        result = await runner.run(agent, message)
    """

    def __init__(
        self,
        max_retries: int = 2,
        base_delay: float = 1.0,
        max_delay: float = 10.0,
    ) -> None:
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.max_delay = max_delay

    async def run(
        self,
        agent: BaseAgent[Any],
        message: AgentTaskMessage,
    ) -> AgentResult:
        """Run the agent with retry on failure."""
        last_result: AgentResult | None = None

        for attempt in range(self.max_retries + 1):
            result = await agent.run(message)

            if result.status == TaskStatus.SUCCESS:
                if attempt > 0:
                    log.info(
                        "retry_succeeded",
                        agent=agent.name,
                        task_id=message.task_id,
                        attempt=attempt + 1,
                    )
                return result

            last_result = result

            if attempt < self.max_retries:
                delay = min(
                    self.base_delay * (2 ** attempt),
                    self.max_delay,
                )
                log.warning(
                    "agent_retry",
                    agent=agent.name,
                    task_id=message.task_id,
                    attempt=attempt + 1,
                    max_retries=self.max_retries,
                    delay_s=delay,
                    error=result.error_message,
                )
                await asyncio.sleep(delay)

        log.error(
            "agent_retries_exhausted",
            agent=agent.name,
            task_id=message.task_id,
            total_attempts=self.max_retries + 1,
            last_error=last_result.error_message if last_result else None,
        )
        return last_result  # type: ignore[return-value]


class CircuitBreaker:
    """
    Prevents cascading failures by stopping calls to a failing service.

    States:
      CLOSED   → calls pass through normally
      OPEN     → calls immediately fail without executing
      HALF_OPEN → one test call allowed; success closes, failure re-opens

    Usage:
        breaker = CircuitBreaker(failure_threshold=5, recovery_timeout=60)
        if breaker.allow_request():
            result = await call_llm()
            if result.ok:
                breaker.record_success()
            else:
                breaker.record_failure()
        else:
            # circuit is open — use fallback
    """

    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: float = 60.0,
    ) -> None:
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout

        self._failure_count = 0
        self._last_failure_time: float = 0.0
        self._state: str = "CLOSED"

    @property
    def state(self) -> str:
        if self._state == "OPEN":
            elapsed = time.monotonic() - self._last_failure_time
            if elapsed >= self.recovery_timeout:
                self._state = "HALF_OPEN"
        return self._state

    def allow_request(self) -> bool:
        """Returns True if the circuit allows a request through."""
        current = self.state
        if current == "CLOSED":
            return True
        if current == "HALF_OPEN":
            return True  # allow one test call
        return False  # OPEN

    def record_success(self) -> None:
        """Record a successful call — resets the breaker to CLOSED."""
        self._failure_count = 0
        self._state = "CLOSED"

    def record_failure(self) -> None:
        """Record a failed call — may trip the breaker to OPEN."""
        self._failure_count += 1
        self._last_failure_time = time.monotonic()

        if self._failure_count >= self.failure_threshold:
            self._state = "OPEN"
            log.warning(
                "circuit_breaker_opened",
                failure_count=self._failure_count,
                threshold=self.failure_threshold,
            )

    def reset(self) -> None:
        """Force-reset the breaker to CLOSED (for testing)."""
        self._failure_count = 0
        self._state = "CLOSED"
        self._last_failure_time = 0.0
