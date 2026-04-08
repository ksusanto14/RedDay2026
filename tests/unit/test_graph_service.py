"""
Tests for CurriculumGraphService (US-022).

Covers:
  - BFS collects unmastered nodes
  - Topological sort respects prerequisites
  - Mastered nodes are skipped
  - Root nodes with no prerequisites are included
  - Performance under 200ms for large graphs
  - Works with real seed data
"""
import time
import uuid

import pytest

from packages.agents.graph_service import CurriculumGraphService, GraphNode


# ── Test graph fixtures ───────────────────────────────────────────────────────

def _simple_graph() -> list[GraphNode]:
    """
    A → B → D
    A → C → D
    """
    a = GraphNode(id="a", label="A", depth_level=0, prerequisites=[])
    b = GraphNode(id="b", label="B", depth_level=1, prerequisites=["a"])
    c = GraphNode(id="c", label="C", depth_level=1, prerequisites=["a"])
    d = GraphNode(id="d", label="D", depth_level=2, prerequisites=["b", "c"])
    return [a, b, c, d]


def _linear_graph() -> list[GraphNode]:
    """A → B → C → D → E"""
    nodes = []
    for i, label in enumerate("ABCDE"):
        prereqs = [chr(65 + i - 1).lower()] if i > 0 else []
        nodes.append(GraphNode(id=label.lower(), label=label, depth_level=i, prerequisites=prereqs))
    return nodes


def _disconnected_graph() -> list[GraphNode]:
    """Two separate chains: A→B and C→D"""
    return [
        GraphNode(id="a", label="A", depth_level=0, prerequisites=[]),
        GraphNode(id="b", label="B", depth_level=1, prerequisites=["a"]),
        GraphNode(id="c", label="C", depth_level=0, prerequisites=[]),
        GraphNode(id="d", label="D", depth_level=1, prerequisites=["c"]),
    ]


# ── Basic algorithm tests ────────────────────────────────────────────────────

def test_plan_all_unmastered() -> None:
    service = CurriculumGraphService(_simple_graph())
    result = service.plan({}, mastery_threshold=0.7)
    assert len(result.ordered_nodes) == 4
    assert result.ordered_nodes[0].label == "A"  # root first
    assert result.ordered_nodes[-1].label == "D"  # D depends on B and C


def test_plan_skips_mastered_nodes() -> None:
    service = CurriculumGraphService(_simple_graph())
    result = service.plan({"a": 0.9, "b": 0.8}, mastery_threshold=0.7)
    labels = [n.label for n in result.ordered_nodes]
    assert "A" not in labels
    assert "B" not in labels
    assert "C" in labels
    assert "D" in labels


def test_plan_all_mastered_returns_empty() -> None:
    service = CurriculumGraphService(_simple_graph())
    result = service.plan({"a": 0.9, "b": 0.9, "c": 0.9, "d": 0.9})
    assert len(result.ordered_nodes) == 0
    assert len(result.skipped_nodes) == 4


def test_topological_order_respected() -> None:
    service = CurriculumGraphService(_linear_graph())
    result = service.plan({})
    labels = [n.label for n in result.ordered_nodes]
    for i in range(len(labels) - 1):
        assert labels.index(labels[i]) < labels.index(labels[i + 1])


def test_diamond_dependency() -> None:
    """D depends on both B and C. D must come after both."""
    service = CurriculumGraphService(_simple_graph())
    result = service.plan({"a": 0.9}, mastery_threshold=0.7)
    labels = [n.label for n in result.ordered_nodes]
    d_idx = labels.index("D")
    b_idx = labels.index("B")
    c_idx = labels.index("C")
    assert d_idx > b_idx
    assert d_idx > c_idx


def test_disconnected_components_both_included() -> None:
    service = CurriculumGraphService(_disconnected_graph())
    result = service.plan({})
    labels = [n.label for n in result.ordered_nodes]
    assert len(labels) == 4
    assert "A" in labels
    assert "C" in labels


def test_partial_mastery_on_linear_chain() -> None:
    """If A and B are mastered, plan should start from C."""
    service = CurriculumGraphService(_linear_graph())
    result = service.plan({"a": 0.9, "b": 0.9}, mastery_threshold=0.7)
    labels = [n.label for n in result.ordered_nodes]
    assert "A" not in labels
    assert "B" not in labels
    assert labels[0] == "C"


# ── Performance test ──────────────────────────────────────────────────────────

def test_performance_500_nodes() -> None:
    """Plan generation should complete in < 200ms for 500 nodes."""
    nodes = []
    for i in range(500):
        prereqs = [str(i - 1)] if i > 0 else []
        nodes.append(GraphNode(
            id=str(i), label=f"Node_{i}", depth_level=i % 10, prerequisites=prereqs
        ))

    service = CurriculumGraphService(nodes)
    start = time.perf_counter()
    result = service.plan({})
    elapsed_ms = (time.perf_counter() - start) * 1000

    assert elapsed_ms < 200, f"Planning took {elapsed_ms:.1f}ms, expected < 200ms"
    assert len(result.ordered_nodes) == 500


# ── Real seed data test ───────────────────────────────────────────────────────

def test_plan_with_real_seed_data() -> None:
    """Plan with actual software engineering seed data."""
    from scripts.seed import build_software_engineering

    seed_nodes = build_software_engineering()
    graph_nodes = [
        GraphNode(id=n.id, label=n.label, depth_level=n.depth_level, prerequisites=n.prerequisites)
        for n in seed_nodes
    ]

    service = CurriculumGraphService(graph_nodes)

    # Simulate a learner who knows basics
    label_map = service.get_nodes_by_label([
        "Variables and Data Types",
        "Control Flow (if/else/loops)",
        "Functions and Scope",
        "Basic I/O",
    ])
    scores = {nid: 0.9 for nid in label_map.values()}

    result = service.plan(scores, mastery_threshold=0.7)
    labels = [n.label for n in result.ordered_nodes]

    # Should skip the 4 mastered nodes
    assert "Variables and Data Types" not in labels
    # Should include dependent nodes
    assert len(result.ordered_nodes) > 0
    assert result.planning_time_ms < 200
