"""
LessonContent model.
"""
import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.models.base import Base, UUIDPrimaryKeyMixin


class LessonContent(Base, UUIDPrimaryKeyMixin):
    """
    Generated lesson for a specific unit + learner combination.
    Cached by cache_key = SHA256(unit_id + profile_hash).
    """
    __tablename__ = "lesson_content"

    unit_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("curriculum_units.id", ondelete="CASCADE"), nullable=False, index=True
    )
    learner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # explain | example | exercise
    format: Mapped[str] = mapped_column(String(20), nullable=False)

    # Full Markdown content
    body: Mapped[str] = mapped_column(Text, nullable=False)

    # Embedded quiz as JSON (QuizQuestion[])
    quiz_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Code exercise as JSON (CodeExercise)
    code_exercise_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    generated_at: Mapped[datetime] = mapped_column(nullable=False)

    # SHA256(unit_id + profile_hash) — used for cache lookup
    cache_key: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)

    # Review status: pending | approved | rejected (for instructor review queue, US-048)
    review_status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")

    # Vector embedding stored as JSON array of floats (pgvector in production)
    # In Sprint 2 we'll switch to pgvector column type
    embedding_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    def __repr__(self) -> str:
        return f"<LessonContent id={self.id} unit_id={self.unit_id} format={self.format!r}>"
