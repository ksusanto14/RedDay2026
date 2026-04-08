"""
Stale Session Re-engagement Service (US-042).

Detects sessions inactive for ≥ N days and generates re-engagement messages.
Caps at 3 emails per session; flags as "churned" after that.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from packages.shared.logging import get_logger

log = get_logger(__name__)


@dataclass
class StaleSession:
    session_id: str
    user_id: str
    last_active_at: datetime
    current_unit_title: str
    completion_pct: float
    email_count: int


@dataclass
class ReengagementMessage:
    session_id: str
    subject: str
    body: str
    resume_link: str
    should_send: bool
    reason: str = ""


class ReengagementService:
    """Generates re-engagement messages for stale sessions."""

    MAX_EMAILS = 3

    def __init__(self, stale_days: int = 7) -> None:
        self.stale_days = stale_days

    def check_session(
        self, session: StaleSession, now: datetime | None = None,
    ) -> ReengagementMessage:
        """Check if a session needs re-engagement and generate message."""
        now = now or datetime.now(timezone.utc)
        days_inactive = (now - session.last_active_at).days

        if days_inactive < self.stale_days:
            return ReengagementMessage(
                session_id=session.session_id,
                subject="", body="", resume_link="",
                should_send=False,
                reason=f"Active {days_inactive} days ago (threshold: {self.stale_days})",
            )

        if session.email_count >= self.MAX_EMAILS:
            return ReengagementMessage(
                session_id=session.session_id,
                subject="", body="", resume_link="",
                should_send=False,
                reason=f"Max emails ({self.MAX_EMAILS}) already sent — session churned",
            )

        resume_link = f"https://ace.app/sessions/{session.session_id}/resume"

        subject = f"Pick up where you left off — {session.current_unit_title}"
        body = (
            f"Hi! You were making great progress on your learning path. "
            f"You're {session.completion_pct:.0%} complete.\n\n"
            f"Your next topic is: **{session.current_unit_title}**\n\n"
            f"It's been {days_inactive} days since your last session. "
            f"Even 15 minutes of learning can make a difference.\n\n"
            f"[Resume Learning]({resume_link})"
        )

        log.info(
            "reengagement_generated",
            session_id=session.session_id,
            days_inactive=days_inactive,
            email_number=session.email_count + 1,
        )

        return ReengagementMessage(
            session_id=session.session_id,
            subject=subject,
            body=body,
            resume_link=resume_link,
            should_send=True,
        )

    def check_batch(
        self, sessions: list[StaleSession], now: datetime | None = None,
    ) -> list[ReengagementMessage]:
        """Check multiple sessions. Returns only those that should_send."""
        return [
            msg for s in sessions
            if (msg := self.check_session(s, now)).should_send
        ]
