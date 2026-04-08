"""
LearnerProfile and KnowledgeNode models.
"""
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from packages.db.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class KnowledgeNode(Base, UUIDPrimaryKeyMixin):
    """
    A node in the domain knowledge graph.
    Prerequisites are stored as a JSON array of node IDs.
    """
    __tablename__ = "knowledge_nodes"

    label: Mapped[str] = mapped_column(String(255), nullable=False)
    domain: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    depth_level: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # JSON array of KnowledgeNode UUIDs: ["uuid1", "uuid2"]
    prerequisites_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    def __repr__(self) -> str:
        return f"<KnowledgeNode id={self.id} label={self.label!r} domain={self.domain!r}>"


class LearnerProfile(Base, TimestampMixin):
    """
    Stores learner goals, availability, and the competency model.
    One profile per user; updated in-place as the learner progresses.
    """
    __tablename__ = "learner_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
        nullable=False,
    )

    # JSON array of LearningGoal objects
    # e.g. [{"domain": "data_science", "targetRole": "ML Engineer"}]
    goals_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    weekly_availability_hours: Mapped[float] = mapped_column(
        Float, nullable=False, default=5.0
    )

    # JSON array of ContentFormat strings: ["text", "exercise", "example"]
    preferred_formats_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # CompetencyModel stored as JSON:
    # {"nodes": {"<node_id>": {"score": 0.8, "confidence": 0.9, ...}}}
    competency_model_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    onboarding_completed_at: Mapped[Optional[datetime]] = mapped_column(
        nullable=True
    )

    # Flag set by goal modification (US-020) to trigger re-planning
    needs_replanning: Mapped[bool] = mapped_column(nullable=False, default=False)

    def __repr__(self) -> str:
        return f"<LearnerProfile user_id={self.user_id}>"
