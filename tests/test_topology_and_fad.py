"""Tests for FAD definitions, topology generation, BFS connectivity, and validation."""

from __future__ import annotations

import pytest

from flexalgo.fad import FlexAlgoDefinition, get_active_fads, get_fad
from flexalgo.topology import Link, Topology, generate_waxman_topology, is_connected_bfs


def test_fad_validation_and_registry() -> None:
    """Standard FADs and invalid input checks."""
    fads = get_active_fads(4)
    assert [f.algo_id for f in fads] == [0, 128, 129, 130, 131]
    assert get_fad(128).metric_type == "delay"
    assert get_fad(128).exclude_colors == frozenset({"red"})
    assert get_fad(131).metric_type == "igp_cost"
    assert get_fad(131).exclude_colors == frozenset({"blue"})

    with pytest.raises(ValueError):
        FlexAlgoDefinition(algo_id=50, name="Bad", metric_type="delay")
    with pytest.raises(ValueError):
        FlexAlgoDefinition(algo_id=128, name="Bad", metric_type="hops")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        get_active_fads(5)
    with pytest.raises(KeyError):
        get_fad(200)


def test_link_and_topology_validation() -> None:
    """Links normalize endpoints and reject invalid parameters."""
    link = Link(4, 1, igp_cost=10, delay=2.5, colour="red")
    assert link.endpoints == (1, 4)
    assert link.other(1) == 4
    assert link.other(4) == 1

    with pytest.raises(ValueError):
        Link(2, 2, igp_cost=1, delay=1.0)
    with pytest.raises(ValueError):
        Link(0, 1, igp_cost=0, delay=1.0)
    with pytest.raises(ValueError):
        Link(0, 1, igp_cost=1, delay=-0.5)
    with pytest.raises(ValueError):
        Link(0, 1, igp_cost=1, delay=1.0, colour="green")

    # Disconnected base graph must be rejected by own BFS check.
    with pytest.raises(ValueError):
        Topology(
            routers=[0, 1, 2, 3],
            links=[Link(0, 1, 5, 1.0), Link(2, 3, 5, 1.0)],
        )


def test_bfs_connectivity_and_waxman_generator() -> None:
    """Generated topologies are connected, properly coloured, and deterministic."""
    topo_a = generate_waxman_topology(
        num_routers=20, excluded_pct=0.15, support_pct=0.75, seed=101
    )
    topo_b = generate_waxman_topology(
        num_routers=20, excluded_pct=0.15, support_pct=0.75, seed=101
    )
    assert topo_a.num_routers == 20
    assert is_connected_bfs(topo_a.routers, topo_a.links)
    assert 3.0 <= topo_a.average_degree <= 4.5
    assert topo_a.links == topo_b.links
    assert topo_a.support_flags == topo_b.support_flags

    m = topo_a.num_links
    expected_per_colour = round(0.15 * m)
    red_count = sum(1 for e in topo_a.links if e.colour == "red")
    blue_count = sum(1 for e in topo_a.links if e.colour == "blue")
    assert red_count == expected_per_colour
    assert blue_count == expected_per_colour

    assert len(topo_a.participants(0)) == 20
    assert len(topo_a.participants(128)) == round(0.75 * 20)

    with pytest.raises(ValueError):
        generate_waxman_topology(num_routers=1)
    with pytest.raises(ValueError):
        generate_waxman_topology(num_routers=9)
    boundary = generate_waxman_topology(num_routers=10, excluded_pct=0.5, support_pct=0)
    assert boundary.num_routers == 10
    assert sum(link.colour == "red" for link in boundary.links) == boundary.num_links // 2
    assert not boundary.participants(128)
    with pytest.raises(ValueError):
        generate_waxman_topology(num_routers=10, excluded_pct=0.6)
    with pytest.raises(ValueError):
        generate_waxman_topology(num_routers=10, support_pct=1.2)
