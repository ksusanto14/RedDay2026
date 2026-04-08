"""
TaskLedgerEntry model — immutable agent audit trail.
Every agent invocation writes one row before executing and updates it on completion.
"""
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.models.base import Base, UUIDPrimaryKeyMixin


class TaskLedgerEntry(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "task_ledger"

    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ace_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # OpenTelemetry trace ID for log-trace correlation
    trace_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    agent_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    task_type: Mapped[str] = mapped_column(String(100), nullable=False)

    # SHA-256 of the serialized input payload
    input_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    # SHA-256 of the serialized output payload (null until complete)
    output_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    # pending | running | success | failed | retried
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")

    latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    tokens_used: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    model_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    created_at: Mapped[datetime] = mapped_column(nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    def __repr__(self) -> str:
        return (
            f"<TaskLedgerEntry id={self.id} agent={self.agent_name!r} "
            f"status={self.status!r}>"
        )
