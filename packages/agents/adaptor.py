"""
Adaptor Agent (US-038) — post-unit performance analysis and curriculum adjustment.

Fires after each unit completion. Analyzes recent assessment history to:
  1. Detect struggle patterns → insert bridging/remediation units
  2. Detect mastery signals → recommend skipping ahead
  3. Produce a CurriculumDiff with plain-language rationale for each change

Struggle: score < 0.7 on 2+ consecutive units, or hints_used > 2 on 2+ units
Mastery:  score >= 0.9 on 3 consecutive units
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from packages.agents.base import AgentTaskMessage, BaseAgent
from packages.shared.logging import get_logger

log = get_logger(__name__)


class DiffAction(str, Enum):
    INSERT = "insert"      # Add a bridging/remediation unit
    SKIP = "skip"          # Mark a unit as skipped (mastery)
    REORDER = "reorder"    # Change unit order
    REGENERATE = "regenerate"  # Regenerate content for a unit


@dataclass
class DiffItem:
    action: DiffAction
    unit_id: str | None = None
    unit_title: str = ""
    reason: str = ""
    position: int | None = None  # For INSERT: where to place the new unit

    def to_dict(self) -> dict[str, Any]:
        return {
            "action": self.action.value,
            "unit_id": self.unit_id,
            "unit_title": self.unit_title,
            "reason": self.reason,
            "position": self.position,
        }


@dataclass
class CurriculumDiff:
    changes: list[DiffItem] = field(default_factory=list)
    overall_rationale: str = ""

    @property
    def has_changes(self) -> bool:
        return len(self.changes) > 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "changes": [c.to_dict() for c in self.changes],
            "overall_rationale": self.overall_rationale,
            "change_count": len(self.changes),
        }


@dataclass
class AssessmentRecord:
    """Lightweight assessment record for analysis."""
    unit_id: str
    unit_title: str
    score: float
    passed: bool
    hints_used: int = 0
    attempt_number: int = 1


class AdaptorAgent(BaseAgent[dict[str, Any]]):
    """
    Analyzes learner performance and recommends curriculum adjustments.
    """

    STRUGGLE_THRESHOLD = 0.7
    MASTERY_THRESHOLD = 0.9
    STRUGGLE_CONSECUTIVE = 2
    MASTERY_CONSECUTIVE = 3

    @property
    def name(self) -> str:
        return "adaptor"

    async def execute(
        self, payload: dict[str, Any], context: AgentTaskMessage
    ) -> dict[str, Any]:
        """
        Payload:
          - recent_assessments: list of {unit_id, unit_title, score, passed, hints_used, attempt_number}
          - remaining_units: list of {unit_id, title, position, instructor_locked}
          - mastery_threshold: float (default 0.7)

        Returns:
          - diff: CurriculumDiff dict
          - pattern_detected: "struggle" | "mastery" | "normal"
        """
        assessments = [
            AssessmentRecord(**a) for a in payload.get("recent_assessments", [])
        ]
        remaining = payload.get("remaining_units", [])
        threshold = payload.get("mastery_threshold", self.STRUGGLE_THRESHOLD)

        diff = CurriculumDiff()
        pattern = "normal"

        if self._detect_struggle(assessments, threshold):
            pattern = "struggle"
            diff = self._build_struggle_diff(assessments, remaining)
        elif self._detect_mastery(assessments):
            pattern = "mastery"
            diff = self._build_mastery_diff(assessments, remaining)
        else:
            diff.overall_rationale = "Performance is on track. No curriculum adjustments needed."

        log.info(
            "adaptor_analysis",
            pattern=pattern,
            changes=len(diff.changes),
            assessments_analyzed=len(assessments),
        )

        return {
            "diff": diff.to_dict(),
            "pattern_detected": pattern,
        }

    def _detect_struggle(self, assessments: list[AssessmentRecord], threshold: float) -> bool:
        """Check for struggle pattern: low scores on recent consecutive units."""
        if len(assessments) < self.STRUGGLE_CONSECUTIVE:
            return False

        recent = assessments[-self.STRUGGLE_CONSECUTIVE:]

        # Pattern 1: consecutive low scores
        low_scores = all(a.score < threshold for a in recent)
        if low_scores:
            return True

        # Pattern 2: excessive hint usage
        high_hints = all(a.hints_used > 2 for a in recent)
        if high_hints:
            return True

        return False

    def _detect_mastery(self, assessments: list[AssessmentRecord]) -> bool:
        """Check for mastery pattern: high scores on recent consecutive units."""
        if len(assessments) < self.MASTERY_CONSECUTIVE:
            return False

        recent = assessments[-self.MASTERY_CONSECUTIVE:]
        return all(a.score >= self.MASTERY_THRESHOLD for a in recent)

    def _build_struggle_diff(
        self,
        assessments: list[AssessmentRecord],
        remaining: list[dict[str, Any]],
    ) -> CurriculumDiff:
        """Build a diff that inserts remediation/bridging units."""
        diff = CurriculumDiff()
        recent_failures = [a for a in assessments[-3:] if a.score < self.STRUGGLE_THRESHOLD]

        for failure in recent_failures:
            diff.changes.append(DiffItem(
                action=DiffAction.REGENERATE,
                unit_id=failure.unit_id,
                unit_title=failure.unit_title,
                reason=(
                    f"Score of {failure.score:.0%} on '{failure.unit_title}' is below the "
                    f"{self.STRUGGLE_THRESHOLD:.0%} mastery threshold. "
                    f"A focused remediation lesson targeting the weak areas will be generated."
                ),
            ))

        # Insert a bridging unit if there are remaining units
        if remaining:
            next_unit = remaining[0]
            if not next_unit.get("instructor_locked"):
                diff.changes.append(DiffItem(
                    action=DiffAction.INSERT,
                    unit_title=f"Review: Foundations for {next_unit['title']}",
                    reason=(
                        "Inserting a bridging review unit to strengthen foundational "
                        "concepts before progressing to more advanced material."
                    ),
                    position=next_unit.get("position", 0),
                ))

        struggle_titles = [a.unit_title for a in recent_failures]
        diff.overall_rationale = (
            f"Struggle pattern detected: low scores on {', '.join(struggle_titles)}. "
            f"Remediation content will be generated and a bridging unit inserted."
        )

        return diff

    def _build_mastery_diff(
        self,
        assessments: list[AssessmentRecord],
        remaining: list[dict[str, Any]],
    ) -> CurriculumDiff:
        """Build a diff that skips upcoming units the learner likely already knows."""
        diff = CurriculumDiff()

        # Skip 1-2 upcoming non-locked units
        skippable = [u for u in remaining if not u.get("instructor_locked")]
        skip_count = min(2, len(skippable))

        for u in skippable[:skip_count]:
            diff.changes.append(DiffItem(
                action=DiffAction.SKIP,
                unit_id=u.get("unit_id"),
                unit_title=u["title"],
                reason=(
                    f"Learner scored ≥{self.MASTERY_THRESHOLD:.0%} on the last "
                    f"{self.MASTERY_CONSECUTIVE} consecutive units, demonstrating strong mastery. "
                    f"Skipping '{u['title']}' to avoid redundant material."
                ),
            ))

        mastery_scores = [f"{a.score:.0%}" for a in assessments[-self.MASTERY_CONSECUTIVE:]]
        diff.overall_rationale = (
            f"Mastery pattern detected: scores of {', '.join(mastery_scores)} "
            f"on the last {self.MASTERY_CONSECUTIVE} units. "
            f"Recommending skipping {skip_count} unit(s) to maintain momentum."
        )

        return diff
