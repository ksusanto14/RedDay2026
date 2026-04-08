"""
Tests for knowledge graph seed data (US-021).

Covers:
  - Each domain has ≥ 50 nodes
  - All graphs are valid DAGs (no cycles)
  - Prerequisites reference valid node IDs
  - Depth levels are non-negative
"""
import pytest

from scripts.seed import (
    build_data_science,
    build_product_management,
    build_software_engineering,
    get_all_seed_nodes,
    validate_dag,
)


def test_software_engineering_node_count() -> None:
    nodes = build_software_engineering()
    assert len(nodes) >= 50, f"Expected ≥50 nodes, got {len(nodes)}"


def test_data_science_node_count() -> None:
    nodes = build_data_science()
    assert len(nodes) >= 50, f"Expected ≥50 nodes, got {len(nodes)}"


def test_product_management_node_count() -> None:
    nodes = build_product_management()
    assert len(nodes) >= 50, f"Expected ≥50 nodes, got {len(nodes)}"


def test_software_engineering_is_dag() -> None:
    assert validate_dag(build_software_engineering()) is True


def test_data_science_is_dag() -> None:
    assert validate_dag(build_data_science()) is True


def test_product_management_is_dag() -> None:
    assert validate_dag(build_product_management()) is True


def test_all_prerequisites_reference_valid_ids() -> None:
    """Every prerequisite ID should reference an existing node."""
    all_nodes = get_all_seed_nodes()
    # Group by domain — prerequisites should only reference within domain
    domains: dict[str, dict[str, str]] = {}
    for n in all_nodes:
        domains.setdefault(n.domain, {})[n.id] = n.label

    for n in all_nodes:
        valid_ids = domains.get(n.domain, {})
        for prereq_id in n.prerequisites:
            assert prereq_id in valid_ids, (
                f"Node '{n.label}' references unknown prerequisite ID: {prereq_id}"
            )


def test_all_depth_levels_non_negative() -> None:
    for n in get_all_seed_nodes():
        assert n.depth_level >= 0, f"Node '{n.label}' has negative depth: {n.depth_level}"


def test_no_self_referencing_prerequisites() -> None:
    for n in get_all_seed_nodes():
        assert n.id not in n.prerequisites, f"Node '{n.label}' is its own prerequisite"


def test_total_node_count() -> None:
    all_nodes = get_all_seed_nodes()
    assert len(all_nodes) >= 150, f"Expected ≥150 total nodes, got {len(all_nodes)}"


def test_unique_ids() -> None:
    all_nodes = get_all_seed_nodes()
    ids = [n.id for n in all_nodes]
    assert len(ids) == len(set(ids)), "Duplicate node IDs found"
