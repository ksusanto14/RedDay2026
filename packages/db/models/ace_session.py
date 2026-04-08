"""
AceSession model — represents a learner's learning session (not an HTTP session).
"""
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class AceSession(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """
    Tracks the state-machine state for an active learner session.
    One AceSession is created per POST /v1/sessions call.
    """
    __tablename__ = "ace_sessions"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    curriculum_plan_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("curriculum_plans.id", ondelete="SET NULL"), nullable=True
    )
    current_unit_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("curriculum_units.id", ondelete="SET NULL"), nullable=True
    )

    # State machine state (§6.3)
    # INITIAL | ONBOARDING | PLANNING | ACTIVE | LESSON_IN_PROGRESS |
    # QUIZ_IN_PROGRESS | REMEDIATION_IN_PROGRESS | UNIT_COMPLETE | CURRICULUM_COMPLETE
    state: Mapped[str] = mapped_column(String(50), nullable=False, default="INITIAL")

    last_active_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Re-engagement email count for stale session detection (US-042)
    reengagement_email_count: Mapped[int] = mapped_column(nullable=False, default=0)

    # ReasoningLog: JSON array of {agent, state, reasoning, timestamp} entries
    reasoning_log_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    def __repr__(self) -> str:
        return f"<AceSession id={self.id} user_id={self.user_id} state={self.state!r}>"
