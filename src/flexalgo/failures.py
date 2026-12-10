"""Bonus B2: Single-link failure reachability-loss evaluation per algorithm."""

from __future__ import annotations

from dataclasses import dataclass

from flexalgo.fad import FlexAlgoDefinition
from flexalgo.pruning import PrunedTopology, connected_components_bfs, prune_topology
from flexalgo.spf import compute_all_spf
from flexalgo.topology import Link, Topology


@dataclass(frozen=True)
class LinkFailureSummary:
    """Reachability impact of failing each single link in ``topology`` one at a time.

    Args:
        algo_id: Algorithm identifier.
        baseline_reach_participants_pct: Pre-failure participant reachability (%).
        baseline_reach_network_pct: Pre-failure network-wide reachability (%).
        mean_post_reach_participants_pct: Mean participant reachability after 1-link failure.
        min_post_reach_participants_pct: Worst-case participant reachability after 1-link failure.
        mean_loss_participants_pct: Mean reachability drop (percentage points, participants).
        max_loss_participants_pct: Worst-case reachability drop (percentage points, participants).
        mean_loss_network_pct: Mean reachability drop (percentage points, all N(N-1) pairs).
        max_loss_network_pct: Worst-case reachability drop (percentage points, all N(N-1) pairs).
        mean_components_post: Mean number of connected components after 1-link failure.
        max_components_post: Worst-case number of connected components after 1-link failure.
        num_links_tested: Number of single-link failures evaluated (|E|).

    Complexity:
        O(1).
    """

    algo_id: int
    baseline_reach_participants_pct: float
    baseline_reach_network_pct: float
    mean_post_reach_participants_pct: float
    min_post_reach_participants_pct: float
    mean_loss_participants_pct: float
    max_loss_participants_pct: float
    mean_loss_network_pct: float
    max_loss_network_pct: float
    mean_components_post: float
    max_components_post: int
    num_links_tested: int


def _without_single_link(pruned: PrunedTopology, failed: Link) -> PrunedTopology:
    """Return a ``PrunedTopology`` with ``failed`` removed if present."""
    remaining = tuple(link for link in pruned.active_links if link.endpoints != failed.endpoints)
    return PrunedTopology(
        algo_id=pruned.algo_id,
        metric_type=pruned.metric_type,
        active_nodes=pruned.active_nodes,
        active_links=remaining,
        removed_nodes=pruned.removed_nodes,
        removed_links_by_colour=pruned.removed_links_by_colour,
        removed_links_by_support=pruned.removed_links_by_support,
    )


def _reachability_counts(pruned: PrunedTopology, total_routers: int) -> tuple[float, float, int]:
    """Compute (participant_reach_pct, network_reach_pct, num_components) cleanly."""
    p = pruned.num_active_nodes
    total_net_pairs = total_routers * (total_routers - 1)
    part_pairs = p * (p - 1) if p >= 2 else 0

    # Connected component sizes give exact undirected reachable ordered pairs: sum c*(c-1).
    # Also cross-verified via SPF when needed; here we run SPF explicitly for consistency.
    spf_res = compute_all_spf(pruned)
    reachable = sum(len(spf_res.paths.get(u, {})) for u in pruned.active_nodes)
    comps = connected_components_bfs(pruned)

    reach_part = (reachable / part_pairs) * 100.0 if part_pairs > 0 else 0.0
    reach_net = (reachable / total_net_pairs) * 100.0 if total_net_pairs > 0 else 0.0
    return reach_part, reach_net, len(comps)


def evaluate_single_link_failures(
    topology: Topology,
    fads: list[FlexAlgoDefinition],
) -> dict[int, LinkFailureSummary]:
    """Fail every link in ``topology`` one by one and measure reachability loss per algorithm.

    Args:
        topology: Base SR-MPLS ``Topology``.
        fads: List of ``FlexAlgoDefinition`` objects to evaluate.

    Returns:
        Mapping ``algo_id -> LinkFailureSummary``.

    Complexity:
        O(|E| * |fads| * P * (P + |E|) log P).
    """
    n = topology.num_routers
    summaries: dict[int, LinkFailureSummary] = {}

    for fad in fads:
        base_pruned = prune_topology(topology, fad)
        base_part, base_net, _ = _reachability_counts(base_pruned, n)
        active_edge_set = {link.endpoints for link in base_pruned.active_links}

        post_part_list: list[float] = []
        loss_part_list: list[float] = []
        loss_net_list: list[float] = []
        comp_list: list[int] = []

        for failed_link in topology.links:
            if failed_link.endpoints not in active_edge_set:
                # Link was already absent from this algorithm's pruned topology -> zero delta.
                post_part_list.append(base_part)
                loss_part_list.append(0.0)
                loss_net_list.append(0.0)
                comp_list.append(len(connected_components_bfs(base_pruned)))
                continue

            post_pruned = _without_single_link(base_pruned, failed_link)
            post_part, post_net, num_comps = _reachability_counts(post_pruned, n)
            post_part_list.append(post_part)
            loss_part_list.append(max(0.0, base_part - post_part))
            loss_net_list.append(max(0.0, base_net - post_net))
            comp_list.append(num_comps)

        m = len(topology.links)
        summaries[fad.algo_id] = LinkFailureSummary(
            algo_id=fad.algo_id,
            baseline_reach_participants_pct=base_part,
            baseline_reach_network_pct=base_net,
            mean_post_reach_participants_pct=sum(post_part_list) / m,
            min_post_reach_participants_pct=min(post_part_list),
            mean_loss_participants_pct=sum(loss_part_list) / m,
            max_loss_participants_pct=max(loss_part_list),
            mean_loss_network_pct=sum(loss_net_list) / m,
            max_loss_network_pct=max(loss_net_list),
            mean_components_post=sum(comp_list) / m,
            max_components_post=max(comp_list),
            num_links_tested=m,
        )

    return summaries
