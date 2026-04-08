"""
Bayesian Competency Model Updater (US-036).

Updates learner competency estimates using Bayes' rule:
  posterior ∝ likelihood × prior

Each knowledge node has:
  - score (0.0–1.0): estimated mastery level
  - confidence (0.0–1.0): how sure we are about the score

After each assessment:
  1. Compute likelihood from assessment score
  2. Update posterior using weighted combination of prior and likelihood
  3. Increase confidence (more evidence = more certainty)
  4. Cascade updates to prerequisite nodes (mastering a topic implies prereqs)
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from packages.shared.logging import get_logger

log = get_logger(__name__)


@dataclass
class CompetencyEstimate:
    score: float        # 0.0–1.0
    confidence: float   # 0.0–1.0
    evidence_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "score": round(self.score, 3),
            "confidence": round(self.confidence, 3),
            "evidence_count": self.evidence_count,
        }


@dataclass
class UpdateResult:
    node_id: str
    old_score: float
    new_score: float
    old_confidence: float
    new_confidence: float
    cascaded_updates: list[str]  # node IDs updated via cascade


class CompetencyUpdater:
    """
    Updates a competency model using Bayesian-inspired updates.

    The update rule:
      new_score = (prior_weight × prior_score) + (evidence_weight × assessment_score)
      prior_weight = old_confidence
      evidence_weight = 1 - old_confidence (adjusted by assessment quality)
      new_confidence = min(1.0, old_confidence + confidence_gain)
    """

    # How much a single assessment can shift confidence
    CONFIDENCE_GAIN_PER_ASSESSMENT = 0.1

    # Minimum confidence boost even for borderline results
    MIN_CONFIDENCE_GAIN = 0.03

    # How much to cascade to prerequisites (diminishing)
    CASCADE_FACTOR = 0.3

    def update(
        self,
        competency_model: dict[str, dict[str, Any]],
        node_id: str,
        assessment_score: float,
        prerequisites: list[str] | None = None,
    ) -> UpdateResult:
        """
        Update the competency estimate for a node based on an assessment result.

        Args:
            competency_model: mutable dict {node_id: {score, confidence, evidence_count}}
            node_id: the node being assessed
            assessment_score: 0.0–1.0 from the assessment
            prerequisites: node IDs that are prerequisites of this node

        Returns:
            UpdateResult with old/new scores and cascaded updates.
        """
        # Get or create the estimate
        if node_id not in competency_model:
            competency_model[node_id] = {
                "score": 0.5,  # uninformative prior
                "confidence": 0.1,
                "evidence_count": 0,
            }

        est = competency_model[node_id]
        old_score = est["score"]
        old_confidence = est["confidence"]

        # Bayesian-inspired update
        prior_weight = old_confidence
        evidence_weight = 1.0 - old_confidence

        new_score = (prior_weight * old_score) + (evidence_weight * assessment_score)
        new_score = max(0.0, min(1.0, new_score))

        # Confidence update: grows with evidence, shrinks if result contradicts prior
        agreement = 1.0 - abs(old_score - assessment_score)
        confidence_gain = (
            self.CONFIDENCE_GAIN_PER_ASSESSMENT * agreement
            + self.MIN_CONFIDENCE_GAIN
        )
        new_confidence = min(1.0, old_confidence + confidence_gain)

        # Apply update
        est["score"] = round(new_score, 3)
        est["confidence"] = round(new_confidence, 3)
        est["evidence_count"] = est.get("evidence_count", 0) + 1

        # Cascade to prerequisites
        cascaded = []
        if prerequisites:
            for prereq_id in prerequisites:
                if prereq_id in competency_model:
                    self._cascade_update(competency_model, prereq_id, new_score)
                    cascaded.append(prereq_id)

        result = UpdateResult(
            node_id=node_id,
            old_score=old_score,
            new_score=est["score"],
            old_confidence=old_confidence,
            new_confidence=est["confidence"],
            cascaded_updates=cascaded,
        )

        log.info(
            "competency_updated",
            node_id=node_id,
            old_score=f"{old_score:.3f}",
            new_score=f"{est['score']:.3f}",
            confidence=f"{est['confidence']:.3f}",
            assessment_score=f"{assessment_score:.3f}",
            cascaded=len(cascaded),
        )

        return result

    def _cascade_update(
        self,
        model: dict[str, dict[str, Any]],
        prereq_id: str,
        child_score: float,
    ) -> None:
        """
        If a learner masters a child node, we gain confidence that they
        know the prerequisite too. Apply a diminished upward update.
        """
        est = model[prereq_id]
        # Only boost, never decrease prerequisites
        cascade_score = child_score * self.CASCADE_FACTOR + est["score"] * (1 - self.CASCADE_FACTOR)
        if cascade_score > est["score"]:
            est["score"] = round(cascade_score, 3)
            est["confidence"] = round(min(1.0, est["confidence"] + self.MIN_CONFIDENCE_GAIN), 3)

    def bulk_update(
        self,
        competency_model: dict[str, dict[str, Any]],
        results: list[dict[str, Any]],
    ) -> list[UpdateResult]:
        """
        Apply multiple assessment results in sequence.

        Each result dict: {node_id, assessment_score, prerequisites}
        """
        updates = []
        for r in results:
            update = self.update(
                competency_model,
                r["node_id"],
                r["assessment_score"],
                r.get("prerequisites"),
            )
            updates.append(update)
        return updates
