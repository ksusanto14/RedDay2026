"""
Tests for Bayesian Competency Updater (US-036).

Covers:
  - High assessment score increases node score
  - Low assessment score decreases node score
  - Confidence increases with each assessment
  - Strong prior resists change more than weak prior
  - Cascade updates boost prerequisite scores
  - Bulk update applies multiple results
  - Expected Bayesian curve over 10 assessments
"""
import pytest
from packages.agents.bayesian import CompetencyUpdater


def _fresh_model() -> dict:
    return {
        "node_a": {"score": 0.5, "confidence": 0.2, "evidence_count": 0},
        "node_b": {"score": 0.3, "confidence": 0.1, "evidence_count": 0},
        "prereq": {"score": 0.6, "confidence": 0.3, "evidence_count": 1},
    }


def test_high_score_increases_estimate() -> None:
    updater = CompetencyUpdater()
    model = _fresh_model()
    result = updater.update(model, "node_a", assessment_score=0.9)
    assert result.new_score > result.old_score


def test_low_score_decreases_estimate() -> None:
    updater = CompetencyUpdater()
    model = _fresh_model()
    result = updater.update(model, "node_a", assessment_score=0.1)
    assert result.new_score < result.old_score


def test_confidence_increases_with_evidence() -> None:
    updater = CompetencyUpdater()
    model = _fresh_model()
    result = updater.update(model, "node_a", assessment_score=0.8)
    assert result.new_confidence > result.old_confidence


def test_strong_prior_resists_change() -> None:
    updater = CompetencyUpdater()
    # Strong prior (high confidence)
    model_strong = {"node": {"score": 0.5, "confidence": 0.9, "evidence_count": 10}}
    r1 = updater.update(model_strong, "node", assessment_score=0.9)
    delta_strong = abs(r1.new_score - r1.old_score)

    # Weak prior (low confidence)
    model_weak = {"node": {"score": 0.5, "confidence": 0.1, "evidence_count": 0}}
    r2 = updater.update(model_weak, "node", assessment_score=0.9)
    delta_weak = abs(r2.new_score - r2.old_score)

    assert delta_weak > delta_strong, "Weak prior should shift more than strong prior"


def test_cascade_to_prerequisites() -> None:
    updater = CompetencyUpdater()
    model = _fresh_model()
    old_prereq = model["prereq"]["score"]
    result = updater.update(model, "node_a", assessment_score=0.95, prerequisites=["prereq"])
    # Prereq should be nudged upward
    assert model["prereq"]["score"] >= old_prereq
    assert "prereq" in result.cascaded_updates


def test_cascade_never_decreases_prereq() -> None:
    updater = CompetencyUpdater()
    model = {"child": {"score": 0.3, "confidence": 0.2, "evidence_count": 0},
             "prereq": {"score": 0.8, "confidence": 0.5, "evidence_count": 3}}
    updater.update(model, "child", assessment_score=0.1, prerequisites=["prereq"])
    # Prereq score should NOT decrease even though child scored low
    assert model["prereq"]["score"] >= 0.8


def test_new_node_created_if_missing() -> None:
    updater = CompetencyUpdater()
    model = {}
    result = updater.update(model, "new_node", assessment_score=0.8)
    assert "new_node" in model
    assert result.new_score > 0.5  # moved from 0.5 prior toward 0.8


def test_evidence_count_increments() -> None:
    updater = CompetencyUpdater()
    model = _fresh_model()
    updater.update(model, "node_a", assessment_score=0.7)
    assert model["node_a"]["evidence_count"] == 1
    updater.update(model, "node_a", assessment_score=0.8)
    assert model["node_a"]["evidence_count"] == 2


def test_bulk_update() -> None:
    updater = CompetencyUpdater()
    model = _fresh_model()
    results = updater.bulk_update(model, [
        {"node_id": "node_a", "assessment_score": 0.9},
        {"node_id": "node_b", "assessment_score": 0.2},
    ])
    assert len(results) == 2
    assert model["node_a"]["score"] > 0.5
    assert model["node_b"]["score"] < 0.3


def test_convergence_over_10_assessments() -> None:
    """Score should converge toward true mastery over repeated assessments."""
    updater = CompetencyUpdater()
    model = {"node": {"score": 0.5, "confidence": 0.1, "evidence_count": 0}}

    # Simulate a learner who truly knows the material (scores ~0.85)
    for _ in range(10):
        updater.update(model, "node", assessment_score=0.85)

    # After 10 consistent assessments, score should be close to 0.85
    assert abs(model["node"]["score"] - 0.85) < 0.1
    # Confidence should be high
    assert model["node"]["confidence"] > 0.7


def test_scores_stay_in_bounds() -> None:
    updater = CompetencyUpdater()
    model = {"node": {"score": 0.99, "confidence": 0.99, "evidence_count": 50}}
    updater.update(model, "node", assessment_score=1.0)
    assert 0.0 <= model["node"]["score"] <= 1.0
    assert 0.0 <= model["node"]["confidence"] <= 1.0
