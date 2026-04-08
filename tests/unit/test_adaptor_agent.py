"""
Tests for Adaptor Agent (US-038).

Covers:
  - Struggle detection (2+ consecutive low scores)
  - Mastery detection (3 consecutive high scores)
  - Normal performance produces no changes
  - Struggle diff inserts bridging unit + regenerates failed units
  - Mastery diff skips upcoming units
  - Instructor-locked units not skipped
  - Hint-based struggle detection
"""
import pytest
from packages.agents.base import AgentTaskMessage
from packages.agents.adaptor import AdaptorAgent


def _msg(
    assessments: list[dict],
    remaining: list[dict] | None = None,
) -> AgentTaskMessage:
    return AgentTaskMessage(
        session_id="test",
        agent_name="adaptor",
        task_type="analyze",
        payload={
            "recent_assessments": assessments,
            "remaining_units": remaining or [
                {"unit_id": "u1", "title": "Next Topic", "position": 5, "instructor_locked": False},
                {"unit_id": "u2", "title": "After That", "position": 6, "instructor_locked": False},
            ],
            "mastery_threshold": 0.7,
        },
    )


def _assess(score: float, title: str = "Unit", hints: int = 0) -> dict:
    return {
        "unit_id": f"uid-{title.lower().replace(' ', '-')}",
        "unit_title": title,
        "score": score,
        "passed": score >= 0.7,
        "hints_used": hints,
        "attempt_number": 1,
    }


# ── Pattern detection ─────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_struggle_detected_consecutive_low_scores() -> None:
    agent = AdaptorAgent()
    result = await agent.run(_msg([
        _assess(0.5, "Unit A"),
        _assess(0.4, "Unit B"),
    ]))
    assert result.output["pattern_detected"] == "struggle"


@pytest.mark.asyncio
async def test_mastery_detected_consecutive_high_scores() -> None:
    agent = AdaptorAgent()
    result = await agent.run(_msg([
        _assess(0.95, "Unit A"),
        _assess(0.92, "Unit B"),
        _assess(0.91, "Unit C"),
    ]))
    assert result.output["pattern_detected"] == "mastery"


@pytest.mark.asyncio
async def test_normal_no_pattern() -> None:
    agent = AdaptorAgent()
    result = await agent.run(_msg([
        _assess(0.75, "Unit A"),
        _assess(0.80, "Unit B"),
    ]))
    assert result.output["pattern_detected"] == "normal"
    assert result.output["diff"]["change_count"] == 0


@pytest.mark.asyncio
async def test_single_assessment_no_pattern() -> None:
    agent = AdaptorAgent()
    result = await agent.run(_msg([_assess(0.3, "Unit A")]))
    assert result.output["pattern_detected"] == "normal"


@pytest.mark.asyncio
async def test_hint_based_struggle() -> None:
    agent = AdaptorAgent()
    result = await agent.run(_msg([
        _assess(0.75, "Unit A", hints=3),
        _assess(0.72, "Unit B", hints=4),
    ]))
    assert result.output["pattern_detected"] == "struggle"


# ── Diff content ──────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_struggle_diff_has_regenerate_action() -> None:
    agent = AdaptorAgent()
    result = await agent.run(_msg([
        _assess(0.4, "Bad Unit A"),
        _assess(0.3, "Bad Unit B"),
    ]))
    diff = result.output["diff"]
    actions = [c["action"] for c in diff["changes"]]
    assert "regenerate" in actions


@pytest.mark.asyncio
async def test_struggle_diff_has_insert_bridging() -> None:
    agent = AdaptorAgent()
    result = await agent.run(_msg([
        _assess(0.4, "Fail A"),
        _assess(0.3, "Fail B"),
    ]))
    diff = result.output["diff"]
    actions = [c["action"] for c in diff["changes"]]
    assert "insert" in actions


@pytest.mark.asyncio
async def test_mastery_diff_skips_units() -> None:
    agent = AdaptorAgent()
    result = await agent.run(_msg([
        _assess(0.95, "A"), _assess(0.92, "B"), _assess(0.91, "C"),
    ]))
    diff = result.output["diff"]
    actions = [c["action"] for c in diff["changes"]]
    assert "skip" in actions
    assert len([a for a in actions if a == "skip"]) <= 2


@pytest.mark.asyncio
async def test_mastery_skips_max_2_units() -> None:
    agent = AdaptorAgent()
    result = await agent.run(_msg(
        [_assess(0.95, "A"), _assess(0.95, "B"), _assess(0.95, "C")],
        remaining=[
            {"unit_id": f"u{i}", "title": f"Unit {i}", "position": i, "instructor_locked": False}
            for i in range(5)
        ],
    ))
    skips = [c for c in result.output["diff"]["changes"] if c["action"] == "skip"]
    assert len(skips) <= 2


@pytest.mark.asyncio
async def test_instructor_locked_not_skipped() -> None:
    agent = AdaptorAgent()
    result = await agent.run(_msg(
        [_assess(0.95, "A"), _assess(0.95, "B"), _assess(0.95, "C")],
        remaining=[
            {"unit_id": "u1", "title": "Locked Unit", "position": 5, "instructor_locked": True},
        ],
    ))
    skips = [c for c in result.output["diff"]["changes"] if c["action"] == "skip"]
    assert len(skips) == 0


@pytest.mark.asyncio
async def test_diff_has_rationale() -> None:
    agent = AdaptorAgent()
    result = await agent.run(_msg([
        _assess(0.4, "Fail A"), _assess(0.3, "Fail B"),
    ]))
    diff = result.output["diff"]
    assert len(diff["overall_rationale"]) > 20
    for change in diff["changes"]:
        assert len(change["reason"]) > 10


@pytest.mark.asyncio
async def test_empty_assessments_no_crash() -> None:
    agent = AdaptorAgent()
    result = await agent.run(_msg([]))
    assert result.output["pattern_detected"] == "normal"
