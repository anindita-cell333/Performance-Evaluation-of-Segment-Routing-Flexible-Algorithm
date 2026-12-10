"""Segment Routing Flexible Algorithm (Flex-Algo) evaluation package."""

from flexalgo.fad import (
    DEFAULT_ALGO_ID,
    STANDARD_FADS,
    FlexAlgoDefinition,
    get_active_fads,
    get_fad,
)
from flexalgo.metrics import (
    AlgorithmMetrics,
    SimulationResult,
    evaluate_topology,
)
from flexalgo.pruning import PrunedTopology, connected_components_bfs, prune_topology
from flexalgo.sid import SRGB_BASE, SidTable, allocate_sids
from flexalgo.spf import SpfResult, compute_all_spf
from flexalgo.state import RouterState, StateReport, compute_router_states
from flexalgo.topology import (
    Link,
    Topology,
    generate_waxman_topology,
    is_connected_bfs,
)

__all__ = [
    "AlgorithmMetrics",
    "DEFAULT_ALGO_ID",
    "FlexAlgoDefinition",
    "Link",
    "PrunedTopology",
    "RouterState",
    "SRGB_BASE",
    "STANDARD_FADS",
    "SidTable",
    "SimulationResult",
    "SpfResult",
    "StateReport",
    "Topology",
    "allocate_sids",
    "compute_all_spf",
    "compute_router_states",
    "connected_components_bfs",
    "evaluate_topology",
    "generate_waxman_topology",
    "get_active_fads",
    "get_fad",
    "is_connected_bfs",
    "prune_topology",
]
