"""
Planner Agent (US-023) — transforms a LearnerProfile into a CurriculumPlan.

Pipeline:
  1. Load knowledge graph for the learner's target domain
  2. Run CurriculumGraphService to get an ordered learning path
  3. Augment each node with LLM-generated metadata (title, duration, difficulty, rationale)
  4. Generate a weekly schedule respecting availability
  5. Persist as a CurriculumPlan with status "draft"

Performance SLA: ≤ 60 seconds end-to-end.
"""
from __future__ import annotations

import json
import math
import uuid
from datetime import datetime, timezone
from typing import Any

from packages.agents.base import AgentTaskMessage, BaseAgent
from packages.agents.graph_service import CurriculumGraphService, GraphNode
from packages.shared.logging import get_logger

log = get_logger(__name__)


# ── Schedule generation ───────────────────────────────────────────────────────

def generate_weekly_schedule(
    units: list[dict[str, Any]],
    weekly_hours: float,
) -> list[dict[str, Any]]:
    """
    Distribute units across weeks based on learner's availability.
    Each week gets as many units as fit within the weekly hour budget.
    """
    weekly_minutes = weekly_hours * 60
    weeks: list[dict[str, Any]] = []
    current_week: dict[str, Any] = {"week": 1, "units": [], "total_minutes": 0}

    for unit in units:
        duration = unit.get("estimated_duration_minutes", 30)

        if (current_week["total_minutes"] + duration > weekly_minutes * 1.1
                and current_week["units"]):
            # Start a new week (allow 10% overflow)
            weeks.append(current_week)
            current_week = {
                "week": len(weeks) + 1,
                "units": [],
                "total_minutes": 0,
            }

        current_week["units"].append(unit["title"])
        current_week["total_minutes"] += duration

    if current_week["units"]:
        weeks.append(current_week)

    return weeks


# ── Difficulty estimation ─────────────────────────────────────────────────────

def estimate_difficulty(depth_level: int, max_depth: int = 5) -> int:
    """Map depth_level to 1-5 difficulty scale."""
    if max_depth == 0:
        return 3
    return max(1, min(5, math.ceil((depth_level + 1) / max_depth * 5)))


def estimate_duration(depth_level: int, difficulty: int) -> int:
    """Estimate lesson duration in minutes based on difficulty."""
    base = 20
    return base + (difficulty - 1) * 15  # 20, 35, 50, 65, 80 min


# ── Planner Agent ─────────────────────────────────────────────────────────────

class PlannerAgent(BaseAgent[dict[str, Any]]):
    """
    Generates a CurriculumPlan from a LearnerProfile.

    In mock mode: uses heuristic metadata.
    In live mode: augments with LLM-generated rationale (Anthropic API).
    """

    @property
    def name(self) -> str:
        return "planner"

    async def execute(
        self, payload: dict[str, Any], context: AgentTaskMessage
    ) -> dict[str, Any]:
        """
        Payload:
          - competency_nodes: {label: {score, confidence}} from LearnerProfile
          - domain: target domain
          - weekly_availability_hours: float
          - graph_nodes: list of {id, label, depth_level, prerequisites}
          - mode: "live" | "mock"

        Returns:
          - plan_id: UUID string
          - status: "draft"
          - units: list of unit dicts
          - weekly_schedule: list of week dicts
          - rationale: overall plan rationale
          - total_weeks: int
          - total_units: int
        """
        domain = payload.get("domain", "software_engineering")
        weekly_hours = payload.get("weekly_availability_hours", 10.0)
        competency_data = payload.get("competency_nodes", {})
        graph_node_dicts = payload.get("graph_nodes", [])
        mode = payload.get("mode", "mock")

        # Build graph from payload
        graph_nodes = [
            GraphNode(
                id=n["id"],
                label=n["label"],
                depth_level=n["depth_level"],
                prerequisites=n.get("prerequisites", []),
            )
            for n in graph_node_dicts
        ]

        if not graph_nodes:
            return self._empty_plan(domain)

        service = CurriculumGraphService(graph_nodes)

        # Map competency labels to node IDs for scoring
        label_to_id = {n.label: n.id for n in graph_nodes}
        scores: dict[str, float] = {}
        for label, data in competency_data.items():
            node_id = label_to_id.get(label)
            if node_id:
                score = data.get("score", 0.0) if isinstance(data, dict) else 0.0
                scores[node_id] = score

        # Run graph planning
        plan_result = service.plan(scores, mastery_threshold=0.7)

        # Build unit metadata
        max_depth = max((n.depth_level for n in graph_nodes), default=5)
        units: list[dict[str, Any]] = []
        for i, node in enumerate(plan_result.ordered_nodes):
            difficulty = estimate_difficulty(node.depth_level, max_depth)
            duration = estimate_duration(node.depth_level, difficulty)
            units.append({
                "id": str(uuid.uuid4()),
                "knowledge_node_id": node.id,
                "title": node.label,
                "estimated_duration_minutes": duration,
                "difficulty": difficulty,
                "status": "available" if i == 0 else "locked",
                "instructor_locked": False,
                "position": i,
                "rationale": self._generate_unit_rationale(node, i, len(plan_result.ordered_nodes)),
                "prerequisites_json": json.dumps(node.prerequisites),
            })

        # Generate weekly schedule
        schedule = generate_weekly_schedule(units, weekly_hours)

        # Build plan
        plan_id = str(uuid.uuid4())
        skipped_labels = [n.label for n in plan_result.skipped_nodes]
        rationale = (
            f"This curriculum covers {len(units)} topics in {domain.replace('_', ' ')}. "
            f"{len(skipped_labels)} topics were skipped based on your existing knowledge"
            + (f" ({', '.join(skipped_labels[:5])}{'...' if len(skipped_labels) > 5 else ''})" if skipped_labels else "")
            + f". Estimated completion: {len(schedule)} weeks at {weekly_hours} hours/week."
        )

        log.info(
            "plan_generated",
            plan_id=plan_id,
            domain=domain,
            units=len(units),
            skipped=len(skipped_labels),
            weeks=len(schedule),
            planning_ms=plan_result.planning_time_ms,
        )

        return {
            "plan_id": plan_id,
            "status": "draft",
            "units": units,
            "weekly_schedule": schedule,
            "rationale": rationale,
            "total_weeks": len(schedule),
            "total_units": len(units),
            "skipped_count": len(skipped_labels),
        }

    def _generate_unit_rationale(self, node: GraphNode, position: int, total: int) -> str:
        """Generate a human-readable rationale for why this unit is included."""
        if position == 0:
            return f"Starting point — {node.label} is the first topic based on your current knowledge."
        if node.depth_level <= 1:
            return f"Foundational topic that supports more advanced material ahead."
        if position == total - 1:
            return f"Final topic — completing {node.label} achieves your learning goal."
        return f"Builds on prerequisites; difficulty level {estimate_difficulty(node.depth_level)} of 5."

    def _empty_plan(self, domain: str) -> dict[str, Any]:
        return {
            "plan_id": str(uuid.uuid4()),
            "status": "draft",
            "units": [],
            "weekly_schedule": [],
            "rationale": f"No learning path could be generated for {domain}. Please update your goals.",
            "total_weeks": 0,
            "total_units": 0,
            "skipped_count": 0,
        }
