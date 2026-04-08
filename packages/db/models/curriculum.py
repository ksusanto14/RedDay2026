"""
CurriculumPlan, CurriculumUnit, and CurriculumPlanVersion models.
"""
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from packages.db.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class CurriculumPlan(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "curriculum_plans"

    learner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # draft | active | completed | archived
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")

    # Plain-language explanation of why the plan was structured this way
    rationale: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # JSON WeeklySchedule object
    weekly_schedule_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Incremented on each Adaptor Agent revision (US-041)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    # Relationships
    units: Mapped[list["CurriculumUnit"]] = relationship(
        back_populates="plan",
        order_by="CurriculumUnit.position",
        lazy="select",
        cascade="all, delete-orphan",
    )
    versions: Mapped[list["CurriculumPlanVersion"]] = relationship(
        back_populates="plan", lazy="select", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<CurriculumPlan id={self.id} learner_id={self.learner_id} status={self.status!r}>"


class CurriculumUnit(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "curriculum_units"

    plan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("curriculum_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    knowledge_node_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("knowledge_nodes.id", ondelete="SET NULL"), nullable=True
    )

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    estimated_duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=30)

    # 1–5 difficulty scale
    difficulty: Mapped[int] = mapped_column(Integer, nullable=False, default=3)

    # JSON array of CurriculumUnit UUIDs (prerequisite units)
    prerequisites_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # locked | available | in_progress | mastered | skipped
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="locked")

    # Instructor-locked units are excluded from Adaptor Agent diffs (US-047)
    instructor_locked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # LLM-generated rationale for why this unit is in the plan
    rationale: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Ordering within the plan
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Relationship
    plan: Mapped["CurriculumPlan"] = relationship(back_populates="units")

    def __repr__(self) -> str:
        return f"<CurriculumUnit id={self.id} title={self.title!r} status={self.status!r}>"


class CurriculumPlanVersion(Base, UUIDPrimaryKeyMixin):
    """
    Snapshot of a CurriculumPlan at a specific version.
    Written by the Adaptor Agent before applying each diff (US-041).
    """
    __tablename__ = "curriculum_plan_versions"

    plan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("curriculum_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)

    # Full plan snapshot as JSON
    snapshot_json: Mapped[str] = mapped_column(Text, nullable=False)

    # Human-readable summary of what changed in this version
    change_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(nullable=False)

    # Relationship
    plan: Mapped["CurriculumPlan"] = relationship(back_populates="versions")

    def __repr__(self) -> str:
        return (
            f"<CurriculumPlanVersion plan_id={self.plan_id} version={self.version_number}>"
        )
