"""
Tests for Stale Session Re-engagement Service (US-042).
"""
import pytest
from datetime import datetime, timedelta, timezone
from packages.agents.reengagement import ReengagementService, StaleSession


def _session(days_ago: int = 10, emails: int = 0) -> StaleSession:
    return StaleSession(
        session_id="sess-001",
        user_id="user-001",
        last_active_at=datetime.now(timezone.utc) - timedelta(days=days_ago),
        current_unit_title="Linear Regression",
        completion_pct=0.35,
        email_count=emails,
    )


def test_stale_session_gets_email() -> None:
    svc = ReengagementService(stale_days=7)
    msg = svc.check_session(_session(days_ago=10))
    assert msg.should_send is True
    assert "Linear Regression" in msg.subject
    assert "35%" in msg.body
    assert msg.resume_link.startswith("https://")


def test_active_session_no_email() -> None:
    svc = ReengagementService(stale_days=7)
    msg = svc.check_session(_session(days_ago=3))
    assert msg.should_send is False


def test_max_emails_reached() -> None:
    svc = ReengagementService(stale_days=7)
    msg = svc.check_session(_session(days_ago=30, emails=3))
    assert msg.should_send is False
    assert "churned" in msg.reason.lower()


def test_exactly_at_threshold() -> None:
    svc = ReengagementService(stale_days=7)
    msg = svc.check_session(_session(days_ago=7))
    assert msg.should_send is True


def test_one_below_threshold() -> None:
    svc = ReengagementService(stale_days=7)
    msg = svc.check_session(_session(days_ago=6))
    assert msg.should_send is False


def test_batch_check_filters() -> None:
    svc = ReengagementService(stale_days=7)
    sessions = [
        _session(days_ago=10, emails=0),  # should send
        _session(days_ago=3, emails=0),   # active
        _session(days_ago=20, emails=3),  # maxed out
    ]
    # Give each a unique session_id
    for i, s in enumerate(sessions):
        s.session_id = f"sess-{i}"

    results = svc.check_batch(sessions)
    assert len(results) == 1
    assert results[0].session_id == "sess-0"


def test_resume_link_contains_session_id() -> None:
    svc = ReengagementService(stale_days=7)
    msg = svc.check_session(_session(days_ago=10))
    assert "sess-001" in msg.resume_link


def test_custom_stale_days() -> None:
    svc = ReengagementService(stale_days=14)
    msg = svc.check_session(_session(days_ago=10))
    assert msg.should_send is False  # 10 < 14
