"""
Tests for Planner Agent (US-023).

Covers:
  - Generates a plan with ordered units
  - Skips mastered topics
  - Assigns difficulty and duration
  - Generates weekly schedule
  - Empty graph produces empty plan
  - Rationale is human-readable
"""
import pytest
from typing import Any

from packages.agents.base import AgentTaskMessage
from packages.agents.planner import PlannerAgent, generate_weekly_schedule, estimate_difficulty


def _seed_nodes(domain: str = "software_engineering") -> list[dict[str, Any]]:
    """Load real seed nodes for testing."""
    from scripts.seed import get_all_seed_nodes
    return [
        {"id": n.id, "label": n.label, "depth_level": n.depth_level, "prerequisites": n.prerequisites}
        for n in get_all_seed_nodes() if n.domain == domain
    ]


def _msg(
    domain: str = "software_engineering",
    competency: dict | None = None,
    hours: float = 10.0,
) -> AgentTaskMessage:
    return AgentTaskMessage(
        session_id="test",
        agent_name="planner",
        task_type="generate_plan",
        payload={
            "domain": domain,
            "weekly_availability_hours": hours,
            "competency_nodes": competency or {},
            "graph_nodes": _seed_nodes(domain),
            "mode": "mock",
        },
    )


@pytest.mark.asyncio
async def test_generates_plan_with_units() -> None:
    agent = PlannerAgent()
    result = await agent.run(_msg())
    output = result.output
    assert output["status"] == "draft"
    assert output["total_units"] > 0
    assert len(output["units"]) == output["total_units"]


@pytest.mark.asyncio
async def test_units_are_ordered_by_position() -> None:
    agent = PlannerAgent()
    result = await agent.run(_msg())
    units = result.output["units"]
    positions = [u["position"] for u in units]
    assert positions == sorted(positions)


@pytest.mark.asyncio
async def test_skips_mastered_topics() -> None:
    competency = {
        "Variables and Data Types": {"score": 0.9, "confidence": 0.8},
        "Control Flow (if/else/loops)": {"score": 0.9, "confidence": 0.8},
        "Functions and Scope": {"score": 0.8, "confidence": 0.7},
        "Basic I/O": {"score": 0.85, "confidence": 0.7},
    }
    agent = PlannerAgent()
    result = await agent.run(_msg(competency=competency))
    titles = [u["title"] for u in result.output["units"]]
    assert "Variables and Data Types" not in titles
    assert result.output["skipped_count"] >= 4


@pytest.mark.asyncio
async def test_difficulty_assigned_1_to_5() -> None:
    agent = PlannerAgent()
    result = await agent.run(_msg())
    for unit in result.output["units"]:
        assert 1 <= unit["difficulty"] <= 5


@pytest.mark.asyncio
async def test_duration_assigned() -> None:
    agent = PlannerAgent()
    result = await agent.run(_msg())
    for unit in result.output["units"]:
        assert unit["estimated_duration_minutes"] >= 20


@pytest.mark.asyncio
async def test_weekly_schedule_generated() -> None:
    agent = PlannerAgent()
    result = await agent.run(_msg(hours=10.0))
    schedule = result.output["weekly_schedule"]
    assert len(schedule) > 0
    assert all("week" in w and "units" in w for w in schedule)


@pytest.mark.asyncio
async def test_schedule_respects_availability() -> None:
    agent = PlannerAgent()
    result = await agent.run(_msg(hours=5.0))
    schedule = result.output["weekly_schedule"]
    for week in schedule:
        # Allow 10% overflow
        assert week["total_minutes"] <= 5 * 60 * 1.1 + 80  # + one unit overflow


@pytest.mark.asyncio
async def test_rationale_is_readable() -> None:
    agent = PlannerAgent()
    result = await agent.run(_msg())
    rationale = result.output["rationale"]
    assert len(rationale) > 20
    assert "software engineering" in rationale.lower()


@pytest.mark.asyncio
async def test_empty_graph_produces_empty_plan() -> None:
    agent = PlannerAgent()
    msg = AgentTaskMessage(
        session_id="test", agent_name="planner", task_type="generate_plan",
        payload={"domain": "empty", "graph_nodes": [], "competency_nodes": {},
                 "weekly_availability_hours": 10, "mode": "mock"},
    )
    result = await agent.run(msg)
    assert result.output["total_units"] == 0


@pytest.mark.asyncio
async def test_data_science_plan() -> None:
    agent = PlannerAgent()
    result = await agent.run(_msg(domain="data_science"))
    assert result.output["total_units"] > 0
    titles = [u["title"] for u in result.output["units"]]
    assert any("Python" in t or "Statistics" in t or "Regression" in t for t in titles)


# ── Unit function tests ───────────────────────────────────────────────────────

def test_estimate_difficulty_range() -> None:
    for depth in range(10):
        d = estimate_difficulty(depth, max_depth=5)
        assert 1 <= d <= 5


def test_generate_weekly_schedule_basic() -> None:
    units = [
        {"title": "A", "estimated_duration_minutes": 60},
        {"title": "B", "estimated_duration_minutes": 60},
        {"title": "C", "estimated_duration_minutes": 60},
    ]
    weeks = generate_weekly_schedule(units, weekly_hours=2.0)
    assert len(weeks) >= 1
    total_assigned = sum(len(w["units"]) for w in weeks)
    assert total_assigned == 3


def test_schedule_single_week_if_enough_time() -> None:
    units = [{"title": "A", "estimated_duration_minutes": 30}]
    weeks = generate_weekly_schedule(units, weekly_hours=10.0)
    assert len(weeks) == 1
