"""
Task Ledger Service (US-014) — persistent audit trail for every agent invocation.

Every agent call writes a ledger entry BEFORE execution starts (status: pending)
and updates it AFTER completion (status: success | failed).
This enables crash recovery and full session replay.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from packages.agents.base import AgentResult, AgentTaskMessage, TaskStatus
from packages.db.models.task_ledger import TaskLedgerEntry
from packages.shared.logging import get_logger
from packages.shared.security import sha256_hex

log = get_logger(__name__)


async def create_ledger_entry(
    db: AsyncSession,
    message: AgentTaskMessage,
) -> TaskLedgerEntry:
    """Write a PENDING ledger entry before agent execution starts."""
    entry = TaskLedgerEntry(
        id=uuid.UUID(message.task_id),
        session_id=uuid.UUID(message.session_id),
        trace_id=message.trace_id,
        agent_name=message.agent_name,
        task_type=message.task_type,
        input_hash=sha256_hex(str(message.payload)),
        status=TaskStatus.PENDING.value,
        created_at=datetime.now(timezone.utc),
    )
    db.add(entry)
    await db.flush()
    log.info(
        "ledger_entry_created",
        task_id=message.task_id,
        agent=message.agent_name,
        status="pending",
    )
    return entry


async def complete_ledger_entry(
    db: AsyncSession,
    result: AgentResult,
) -> TaskLedgerEntry | None:
    """Update a ledger entry with execution results."""
    stmt = select(TaskLedgerEntry).where(
        TaskLedgerEntry.id == uuid.UUID(result.task_id)
    )
    row = await db.execute(stmt)
    entry = row.scalar_one_or_none()
    if entry is None:
        log.warning("ledger_entry_not_found", task_id=result.task_id)
        return None

    entry.status = result.status.value
    entry.output_hash = sha256_hex(str(result.output))
    entry.latency_ms = result.latency_ms
    entry.tokens_used = result.tokens_used
    entry.model_id = result.model_id
    entry.completed_at = result.completed_at
    entry.error_message = result.error_message

    await db.flush()
    log.info(
        "ledger_entry_completed",
        task_id=result.task_id,
        agent=result.agent_name,
        status=result.status.value,
        latency_ms=result.latency_ms,
    )
    return entry


async def get_session_ledger(
    db: AsyncSession,
    session_id: str,
) -> list[TaskLedgerEntry]:
    """Retrieve all ledger entries for a session, ordered by creation time."""
    stmt = (
        select(TaskLedgerEntry)
        .where(TaskLedgerEntry.session_id == uuid.UUID(session_id))
        .order_by(TaskLedgerEntry.created_at)
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())
