"""Shared fixtures including the hand-checkable 6-node baseline topology."""

from __future__ import annotations

import pytest

from flexalgo.fad import get_active_fads
from flexalgo.topology import Link, Topology


def build_hand_checkable_6node_topology() -> Topology:
    """Construct a deterministic 6-router network for exact hand-calculation checks.

    Graph layout (routers 0..5):
        - (0, 1): cost=2,  delay=10.0 ms, colour="none"
        - (1, 2): cost=2,  delay=10.0 ms, colour="none"
        - (2, 3): cost=2,  delay=10.0 ms, colour="none"
        - (0, 4): cost=10, delay=2.0 ms,  colour="none"
        - (4, 3): cost=10, delay=2.0 ms,  colour="none"
        - (0, 5): cost=2,  delay=1.0 ms,  colour="red"
        - (5, 3): cost=2,  delay=1.0 ms,  colour="none"
        - (1, 4): cost=5,  delay=3.0 ms,  colour="blue"

    Support flags:
        - Algo 0   : {0, 1, 2, 3, 4, 5}
        - Algo 128 : {0, 1, 2, 3, 4}      (Router 5 unsupported; red link (0,5) also excluded)
        - Algo 129 : {0, 1, 2, 3, 4, 5}   (All routers support, but red link (0,5) excluded)

    Expected path 0 -> 3:
        - Algo 0   (IGP cost): 0 -> 5 -> 3 (cost = 4, delay = 2.0 ms)
        - Algo 128 (delay, excl red): 0 -> 4 -> 3 (cost = 20, delay = 4.0 ms)
        - Algo 129 (IGP cost, excl red): 0 -> 1 -> 2 -> 3 (cost = 6, delay = 30.0 ms)

    Expected path 0 -> 2:
        - Algo 0   (IGP cost): 0 -> 1 -> 2 (cost = 4, delay = 20.0 ms)
        - Algo 128 (delay, excl red): 0 -> 4 -> 3 -> 2 (cost = 22, delay = 14.0 ms)
    """
    links = [
        Link(0, 1, igp_cost=2, delay=10.0, colour="none"),
        Link(1, 2, igp_cost=2, delay=10.0, colour="none"),
        Link(2, 3, igp_cost=2, delay=10.0, colour="none"),
        Link(0, 4, igp_cost=10, delay=2.0, colour="none"),
        Link(4, 3, igp_cost=10, delay=2.0, colour="none"),
        Link(0, 5, igp_cost=2, delay=1.0, colour="red"),
        Link(5, 3, igp_cost=2, delay=1.0, colour="none"),
        Link(1, 4, igp_cost=5, delay=3.0, colour="blue"),
    ]
    positions = {
        0: (0.1, 0.5),
        1: (0.4, 0.8),
        2: (0.7, 0.8),
        3: (0.9, 0.5),
        4: (0.5, 0.2),
        5: (0.5, 0.5),
    }
    support_flags = {
        0: frozenset({0, 1, 2, 3, 4, 5}),
        128: frozenset({0, 1, 2, 3, 4}),
        129: frozenset({0, 1, 2, 3, 4, 5}),
    }
    return Topology(
        routers=[0, 1, 2, 3, 4, 5],
        links=links,
        positions=positions,
        support_flags=support_flags,
        seed=None,
        metadata={"name": "hand_checkable_6node"},
    )


@pytest.fixture
def baseline_6node() -> Topology:
    """Pytest fixture providing the hand-checkable 6-node baseline topology."""
    return build_hand_checkable_6node_topology()


@pytest.fixture
def two_flex_fads():
    """Pytest fixture providing [Algo 0, Algo 128, Algo 129]."""
    return get_active_fads(2)
