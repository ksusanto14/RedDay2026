"""
AssessmentResult model.
"""
import uuid
from datetime import datetime

from sqlalchemy import Boolean, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.models.base import Base, UUIDPrimaryKeyMixin


class AssessmentResult(Base, UUIDPrimaryKeyMixin):
    """
    Records the outcome of a single quiz or code exercise submission.
    Multiple attempts per unit are allowed; attempt_number tracks the sequence.
    """
    __tablename__ = "assessment_results"

    learner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    unit_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("curriculum_units.id", ondelete="CASCADE"), nullable=False, index=True
    )
    content_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lesson_content.id", ondelete="CASCADE"), nullable=False
    )

    # 0.0 – 1.0
    score: Mapped[float] = mapped_column(Float, nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)

    # LLM-generated qualitative feedback
    feedback: Mapped[str] = mapped_column(Text, nullable=False, default="")

    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    hints_used: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    time_spent_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    submitted_at: Mapped[datetime] = mapped_column(nullable=False)

    # quiz | exercise | short_answer
    assessment_type: Mapped[str] = mapped_column(String(20), nullable=False, default="quiz")

    def __repr__(self) -> str:
        return (
            f"<AssessmentResult id={self.id} learner_id={self.learner_id} "
            f"score={self.score:.2f} passed={self.passed}>"
        )
