"""
AgentBus — Redis Streams-backed message bus for agent communication.

The Orchestrator publishes task messages; specialist agent workers consume them.
Each agent type has its own consumer group for load balancing.

Sprint 1: full in-memory fallback for testing without Redis.
Sprint 2+: Redis Streams integration (US-012).
"""
from __future__ import annotations

import asyncio
import json
from collections import defaultdict
from collections.abc import Callable, Awaitable
from typing import Any

from packages.agents.base import AgentResult, AgentTaskMessage
from packages.shared.logging import get_logger

log = get_logger(__name__)

# Type for message handler callbacks
MessageHandler = Callable[[AgentTaskMessage], Awaitable[AgentResult]]


class InMemoryBus:
    """
    In-memory implementation of AgentBus for testing and local development.
    Messages are dispatched directly to registered handlers without Redis.
    """

    def __init__(self) -> None:
        self._handlers: dict[str, MessageHandler] = {}
        self._dead_letter: list[AgentTaskMessage] = []
        self._published: list[AgentTaskMessage] = []

    def register(self, agent_name: str, handler: MessageHandler) -> None:
        """Register a handler for a specific agent name."""
        self._handlers[agent_name] = handler
        log.info("bus_handler_registered", agent_name=agent_name)

    async def publish(self, message: AgentTaskMessage) -> AgentResult | None:
        """
        Publish a message and dispatch it immediately to the registered handler.
        Returns the AgentResult if a handler is registered, None otherwise.
        """
        self._published.append(message)
        log.info(
            "bus_publish",
            agent_name=message.agent_name,
            task_id=message.task_id,
            session_id=message.session_id,
        )

        handler = self._handlers.get(message.agent_name)
        if handler is None:
            log.warning("bus_no_handler", agent_name=message.agent_name)
            self._dead_letter.append(message)
            return None

        try:
            return await handler(message)
        except Exception as exc:
            log.error(
                "bus_handler_error",
                agent_name=message.agent_name,
                task_id=message.task_id,
                error=str(exc),
            )
            self._dead_letter.append(message)
            return None

    @property
    def published_messages(self) -> list[AgentTaskMessage]:
        """Access published messages (for test assertions)."""
        return list(self._published)

    @property
    def dead_letters(self) -> list[AgentTaskMessage]:
        """Access dead-lettered messages (for test assertions)."""
        return list(self._dead_letter)

    def clear(self) -> None:
        """Reset all state (for test isolation)."""
        self._handlers.clear()
        self._dead_letter.clear()
        self._published.clear()


class RedisBus:
    """
    Redis Streams implementation of AgentBus.

    Stub in Sprint 1 — full implementation in Sprint 2 (US-012).
    Uses XADD to publish and XREADGROUP with consumer groups to consume.
    """

    STREAM_PREFIX = "ace:agents:tasks"

    def __init__(self, redis_client: Any) -> None:
        self._redis = redis_client

    def _stream_name(self, agent_name: str) -> str:
        return f"{self.STREAM_PREFIX}:{agent_name}"

    async def publish(self, message: AgentTaskMessage) -> None:
        """Publish a task message to the agent's Redis Stream."""
        stream = self._stream_name(message.agent_name)
        data = {
            "task_id": message.task_id,
            "payload": message.model_dump_json(),
        }
        await self._redis.xadd(stream, data)
        log.info(
            "redis_bus_publish",
            stream=stream,
            task_id=message.task_id,
        )

    async def consume(
        self,
        agent_name: str,
        group: str,
        consumer: str,
        handler: MessageHandler,
        batch_size: int = 10,
        block_ms: int = 5000,
    ) -> None:
        """
        Consume messages from a Redis Stream consumer group.
        Runs in a loop — call from a Celery worker or asyncio task.
        """
        stream = self._stream_name(agent_name)

        # Ensure consumer group exists
        try:
            await self._redis.xgroup_create(stream, group, id="0", mkstream=True)
        except Exception:
            pass  # group already exists

        log.info(
            "redis_bus_consumer_start",
            stream=stream,
            group=group,
            consumer=consumer,
        )

        while True:
            messages = await self._redis.xreadgroup(
                groupname=group,
                consumername=consumer,
                streams={stream: ">"},
                count=batch_size,
                block=block_ms,
            )

            if not messages:
                continue

            for _stream_name, entries in messages:
                for msg_id, data in entries:
                    try:
                        task_msg = AgentTaskMessage.model_validate_json(data[b"payload"])
                        await handler(task_msg)
                        await self._redis.xack(stream, group, msg_id)
                    except Exception as exc:
                        log.error(
                            "redis_bus_consume_error",
                            stream=stream,
                            msg_id=msg_id,
                            error=str(exc),
                        )
