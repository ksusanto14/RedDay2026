"""
Curriculum Graph Service (US-022) — BFS + topological sort for learning path generation.

Given a learner's competency model and a target domain, this service:
  1. Loads the knowledge graph for that domain
  2. BFS from known (mastered) nodes, collecting unmastered nodes
  3. Topological sort for prerequisite ordering
  4. Returns an ordered list of knowledge node IDs to learn

Performance target: < 200ms for a 500-node graph.
"""
from __future__ import annotations

import time
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Any

from packages.shared.logging import get_logger

log = get_logger(__name__)


@dataclass
class GraphNode:
    """Lightweight representation of a knowledge node for graph operations."""
    id: str
    label: str
    depth_level: int
    prerequisites: list[str]  # list of node IDs


@dataclass
class PlanResult:
    """Result of the curriculum planning algorithm."""
    ordered_nodes: list[GraphNode]         # topologically sorted learning path
    skipped_nodes: list[GraphNode]         # mastered nodes excluded from path
    total_nodes_in_domain: int
    planning_time_ms: float


class CurriculumGraphService:
    """
    Stateless service that plans a learning path through a knowledge graph.

    Usage:
        service = CurriculumGraphService(nodes)
        result = service.plan(competency_scores, mastery_threshold=0.7)
    """

    def __init__(self, nodes: list[GraphNode]) -> None:
        self._nodes = {n.id: n for n in nodes}
        self._children: dict[str, list[str]] = defaultdict(list)

        # Build adjacency: prerequisite → dependent
        for node in nodes:
            for prereq_id in node.prerequisites:
                if prereq_id in self._nodes:
                    self._children[prereq_id].append(node.id)

    @property
    def node_count(self) -> int:
        return len(self._nodes)

    def plan(
        self,
        competency_scores: dict[str, float],
        mastery_threshold: float = 0.7,
    ) -> PlanResult:
        """
        Generate an ordered learning path.

        Args:
            competency_scores: {node_id: score} where score is 0.0–1.0
            mastery_threshold: nodes scored >= this are considered mastered

        Returns:
            PlanResult with topologically sorted nodes to learn.
        """
        start_time = time.perf_counter()

        # Classify nodes
        mastered: set[str] = set()
        unmastered: set[str] = set()

        for node_id in self._nodes:
            score = competency_scores.get(node_id, 0.0)
            if score >= mastery_threshold:
                mastered.add(node_id)
            else:
                unmastered.add(node_id)

        # BFS from mastered nodes to discover reachable unmastered nodes
        # (nodes whose prerequisites are all mastered or in the plan)
        to_learn = self._bfs_collect(mastered, unmastered)

        # Topological sort the collected nodes
        ordered = self._topological_sort(to_learn)

        elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)

        skipped = [self._nodes[nid] for nid in mastered if nid in self._nodes]
        result = PlanResult(
            ordered_nodes=ordered,
            skipped_nodes=skipped,
            total_nodes_in_domain=len(self._nodes),
            planning_time_ms=elapsed_ms,
        )

        log.info(
            "curriculum_plan_generated",
            to_learn=len(ordered),
            skipped=len(skipped),
            total=len(self._nodes),
            time_ms=elapsed_ms,
        )

        return result

    def _bfs_collect(
        self,
        mastered: set[str],
        unmastered: set[str],
    ) -> set[str]:
        """
        Iteratively collect unmastered nodes whose prerequisites are all
        satisfied (either mastered or already in the plan).
        Repeats until no new nodes can be added.
        """
        to_learn: set[str] = set()
        satisfied: set[str] = set(mastered)

        changed = True
        while changed:
            changed = False
            for node_id in unmastered:
                if node_id in to_learn:
                    continue
                node = self._nodes[node_id]
                if all(p in satisfied for p in node.prerequisites):
                    to_learn.add(node_id)
                    satisfied.add(node_id)
                    changed = True

        return to_learn

    def _topological_sort(self, node_ids: set[str]) -> list[GraphNode]:
        """
        Kahn's algorithm for topological sort within the selected subset.
        Only considers edges between nodes in the subset.
        """
        if not node_ids:
            return []

        # Build sub-graph
        in_degree: dict[str, int] = {nid: 0 for nid in node_ids}
        sub_children: dict[str, list[str]] = defaultdict(list)

        for nid in node_ids:
            node = self._nodes[nid]
            for prereq in node.prerequisites:
                if prereq in node_ids:
                    in_degree[nid] += 1
                    sub_children[prereq].append(nid)

        # Start with nodes that have no in-edges within the sub-graph
        queue = deque(
            sorted(
                [nid for nid, deg in in_degree.items() if deg == 0],
                key=lambda nid: self._nodes[nid].depth_level,
            )
        )
        result: list[GraphNode] = []

        while queue:
            current = queue.popleft()
            result.append(self._nodes[current])

            for child in sorted(
                sub_children.get(current, []),
                key=lambda nid: self._nodes[nid].depth_level,
            ):
                in_degree[child] -= 1
                if in_degree[child] == 0:
                    queue.append(child)

        return result

    def get_node(self, node_id: str) -> GraphNode | None:
        return self._nodes.get(node_id)

    def get_nodes_by_label(self, labels: list[str]) -> dict[str, str]:
        """Return {label: node_id} for matching labels."""
        label_map = {n.label: n.id for n in self._nodes.values()}
        return {l: label_map[l] for l in labels if l in label_map}
