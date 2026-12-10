"""End-to-end Flex-Algo topology evaluation: delay reduction, reachability, components."""

from __future__ import annotations

from dataclasses import dataclass

from flexalgo.fad import DEFAULT_ALGO_ID, FlexAlgoDefinition
from flexalgo.pruning import PrunedTopology, connected_components_bfs, prune_topology
from flexalgo.sid import SidTable, allocate_sids
from flexalgo.spf import SpfResult, compute_all_spf
from flexalgo.state import StateReport, compute_router_states
from flexalgo.topology import Topology


@dataclass(frozen=True)
class AlgorithmMetrics:
    """Performance and reachability metrics for a single algorithm on one topology.

    Args:
        algo_id: Algorithm identifier.
        metric_type: Metric type ("igp_cost" or "delay").
        num_participants: Number of participating routers P.
        reachable_pairs: Count of reachable ordered pairs (s != d) in pruned topology.
        participant_pairs: Total ordered pairs among participants P*(P-1).
        total_network_pairs: Total ordered pairs across full network N*(N-1).
        reachability_participants_pct: ``reachable_pairs / (P*(P-1)) * 100`` (0 if P<2).
        reachability_network_pct: ``reachable_pairs / (N*(N-1)) * 100``.
        num_components: Connected components among participating routers.
        comparable_pairs: Ordered pairs reachable in both Algo 0 and this algorithm.
        mean_delay_ms: Mean path delay (ms) over reachable pairs in this algorithm.
        mean_algo0_delay_ms: Mean Algo-0 path delay (ms) on the same comparable pairs.
        mean_delay_reduction_pct: Mean ``(d0 - dflex) / d0 * 100`` over comparable pairs.
        mean_delay_reduction_ms: Mean ``(d0 - dflex)`` in ms over comparable pairs.
        mean_cost_penalty_pct: Mean ``(cflex - c0) / c0 * 100`` over comparable pairs.
        pair_delay_reductions_pct: Tuple of per-pair delay reduction percentages.

    Complexity:
        O(P^2) calculation.
    """

    algo_id: int
    metric_type: str
    num_participants: int
    reachable_pairs: int
    participant_pairs: int
    total_network_pairs: int
    reachability_participants_pct: float
    reachability_network_pct: float
    num_components: int
    comparable_pairs: int
    mean_delay_ms: float
    mean_algo0_delay_ms: float
    mean_delay_reduction_pct: float
    mean_delay_reduction_ms: float
    mean_cost_penalty_pct: float
    pair_delay_reductions_pct: tuple[float, ...]


@dataclass(frozen=True)
class SimulationResult:
    """Complete output of evaluating a topology across a list of FADs.

    Args:
        topology: Base SR-MPLS ``Topology``.
        fads: Active ``FlexAlgoDefinition`` list.
        sid_table: Allocated ``SidTable``.
        pruned_topologies: Mapping ``algo_id -> PrunedTopology``.
        spf_results: Mapping ``algo_id -> SpfResult``.
        state_report: Aggregated ``StateReport``.
        algo_metrics: Mapping ``algo_id -> AlgorithmMetrics``.

    Complexity:
        O(|fads| * N^2).
    """

    topology: Topology
    fads: tuple[FlexAlgoDefinition, ...]
    sid_table: SidTable
    pruned_topologies: dict[int, PrunedTopology]
    spf_results: dict[int, SpfResult]
    state_report: StateReport
    algo_metrics: dict[int, AlgorithmMetrics]


def compute_algorithm_metrics(
    topology: Topology,
    fad: FlexAlgoDefinition,
    pruned: PrunedTopology,
    spf_res: SpfResult,
    algo0_spf: SpfResult,
) -> AlgorithmMetrics:
    """Compute reachability, component count, and delay/cost deltas vs Algorithm 0.

    Args:
        topology: Base SR-MPLS ``Topology``.
        fad: Evaluated ``FlexAlgoDefinition``.
        pruned: Pruned topology for ``fad``.
        spf_res: SPF result for ``fad``.
        algo0_spf: SPF result for Algorithm 0 (baseline).

    Returns:
        ``AlgorithmMetrics`` instance with consistent denominators and finite values.

    Complexity:
        O(P^2).
    """
    n = topology.num_routers
    p = pruned.num_active_nodes
    total_network_pairs = n * (n - 1)
    participant_pairs = p * (p - 1) if p >= 2 else 0

    reachable_pairs = 0
    for src in pruned.active_nodes:
        reachable_pairs += len(spf_res.paths.get(src, {}))

    reach_part_pct = (
        (reachable_pairs / participant_pairs) * 100.0 if participant_pairs > 0 else 0.0
    )
    reach_net_pct = (
        (reachable_pairs / total_network_pairs) * 100.0 if total_network_pairs > 0 else 0.0
    )
    components = connected_components_bfs(pruned)

    comparable = 0
    delay_flex_vals: list[float] = []
    delay_0_vals: list[float] = []
    reductions_pct: list[float] = []
    reductions_ms: list[float] = []
    cost_penalties_pct: list[float] = []

    for src in pruned.active_nodes:
        src_paths_flex = spf_res.paths.get(src, {})
        src_paths_0 = algo0_spf.paths.get(src, {})
        for dst in src_paths_flex:
            d_flex = spf_res.path_delays[src][dst]
            if dst not in src_paths_0:
                continue
            comparable += 1
            d_0 = algo0_spf.path_delays[src][dst]
            c_flex = spf_res.path_costs[src][dst]
            c_0 = algo0_spf.path_costs[src][dst]

            delay_flex_vals.append(d_flex)
            delay_0_vals.append(d_0)
            red_ms = d_0 - d_flex
            red_pct = (red_ms / d_0) * 100.0 if d_0 > 0.0 else 0.0
            cost_pen = ((c_flex - c_0) / c_0) * 100.0 if c_0 > 0 else 0.0

            reductions_ms.append(red_ms)
            reductions_pct.append(red_pct)
            cost_penalties_pct.append(cost_pen)

    if comparable > 0:
        mean_d_flex = sum(delay_flex_vals) / comparable
        mean_d_0 = sum(delay_0_vals) / comparable
        mean_red_pct = sum(reductions_pct) / comparable
        mean_red_ms = sum(reductions_ms) / comparable
        mean_cost_pen = sum(cost_penalties_pct) / comparable
    else:
        mean_d_flex = 0.0
        mean_d_0 = 0.0
        mean_red_pct = 0.0
        mean_red_ms = 0.0
        mean_cost_pen = 0.0

    return AlgorithmMetrics(
        algo_id=fad.algo_id,
        metric_type=fad.metric_type,
        num_participants=p,
        reachable_pairs=reachable_pairs,
        participant_pairs=participant_pairs,
        total_network_pairs=total_network_pairs,
        reachability_participants_pct=reach_part_pct,
        reachability_network_pct=reach_net_pct,
        num_components=len(components),
        comparable_pairs=comparable,
        mean_delay_ms=mean_d_flex,
        mean_algo0_delay_ms=mean_d_0,
        mean_delay_reduction_pct=mean_red_pct,
        mean_delay_reduction_ms=mean_red_ms,
        mean_cost_penalty_pct=mean_cost_pen,
        pair_delay_reductions_pct=tuple(reductions_pct),
    )


def evaluate_topology(topology: Topology, fads: list[FlexAlgoDefinition]) -> SimulationResult:
    """Run the full Flex-Algo pipeline (SIDs, pruning, SPF, state, metrics) on ``topology``.

    Args:
        topology: Base SR-MPLS ``Topology``.
        fads: List of ``FlexAlgoDefinition`` objects; must include Algorithm 0.

    Returns:
        ``SimulationResult`` containing all intermediate and summary objects.

    Raises:
        ValueError: If Algorithm 0 is missing from ``fads``.

    Complexity:
        O(|fads| * N * (N + |E|) log N).
    """
    if not any(f.algo_id == DEFAULT_ALGO_ID for f in fads):
        raise ValueError("fads must include default Algorithm 0")

    sid_table = allocate_sids(topology, fads)
    pruned_topologies: dict[int, PrunedTopology] = {}
    spf_results: dict[int, SpfResult] = {}

    for fad in fads:
        pruned = prune_topology(topology, fad)
        pruned_topologies[fad.algo_id] = pruned
        spf_results[fad.algo_id] = compute_all_spf(pruned)

    algo0_spf = spf_results[DEFAULT_ALGO_ID]
    state_report = compute_router_states(topology, spf_results, sid_table)

    algo_metrics: dict[int, AlgorithmMetrics] = {}
    for fad in fads:
        algo_metrics[fad.algo_id] = compute_algorithm_metrics(
            topology=topology,
            fad=fad,
            pruned=pruned_topologies[fad.algo_id],
            spf_res=spf_results[fad.algo_id],
            algo0_spf=algo0_spf,
        )

    return SimulationResult(
        topology=topology,
        fads=tuple(fads),
        sid_table=sid_table,
        pruned_topologies=pruned_topologies,
        spf_results=spf_results,
        state_report=state_report,
        algo_metrics=algo_metrics,
    )
