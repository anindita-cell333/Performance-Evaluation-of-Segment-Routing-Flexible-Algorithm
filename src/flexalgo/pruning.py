"""Own topology pruning and BFS connected-component analysis for Flex-Algo."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from flexalgo.fad import FlexAlgoDefinition
from flexalgo.topology import Link, Topology


@dataclass(frozen=True)
class PrunedTopology:
    """Result of pruning a base topology for a single Flexible Algorithm.

    Args:
        algo_id: Algorithm ID for which this pruned view was computed.
        metric_type: Metric type from the FAD ("igp_cost" or "delay").
        active_nodes: Sorted list of participating router IDs.
        active_links: Sorted list of surviving undirected ``Link`` objects.
        removed_nodes: Sorted list of non-participating router IDs.
        removed_links_by_colour: Sorted list of links pruned due to excluded colour.
        removed_links_by_support: Sorted list of links pruned because an endpoint lacks support.

    Complexity:
        O(|V| + |E|) construction.
    """

    algo_id: int
    metric_type: str
    active_nodes: tuple[int, ...]
    active_links: tuple[Link, ...]
    removed_nodes: tuple[int, ...]
    removed_links_by_colour: tuple[Link, ...]
    removed_links_by_support: tuple[Link, ...]

    @property
    def num_active_nodes(self) -> int:
        """Return count of participating routers P."""
        return len(self.active_nodes)

    @property
    def num_active_links(self) -> int:
        """Return count of surviving links."""
        return len(self.active_links)


def prune_topology(topology: Topology, fad: FlexAlgoDefinition) -> PrunedTopology:
    """Prune routers and links for ``fad`` using pure-Python filtering (no NetworkX).

    Rules (RFC 9350):
        1. Exclude any router that does not advertise support for ``fad.algo_id``.
        2. Exclude any link whose administrative colour belongs to ``fad.exclude_colors``,
           or whose endpoint router was excluded in step 1.

    Args:
        topology: Base SR-MPLS ``Topology``.
        fad: ``FlexAlgoDefinition`` specifying metric and constraints.

    Returns:
        ``PrunedTopology`` ready to be passed to the SPF solver.

    Complexity:
        O(|V| log |V| + |E|).
    """
    active_node_list: list[int] = []
    removed_node_list: list[int] = []
    for router_id in topology.routers:
        if topology.supports(router_id, fad.algo_id):
            active_node_list.append(router_id)
        else:
            removed_node_list.append(router_id)

    active_set = set(active_node_list)
    active_links: list[Link] = []
    removed_by_colour: list[Link] = []
    removed_by_support: list[Link] = []

    for link in topology.links:
        if link.u not in active_set or link.v not in active_set:
            removed_by_support.append(link)
            continue
        if link.colour in fad.exclude_colors:
            removed_by_colour.append(link)
            continue
        active_links.append(link)

    return PrunedTopology(
        algo_id=fad.algo_id,
        metric_type=fad.metric_type,
        active_nodes=tuple(active_node_list),
        active_links=tuple(active_links),
        removed_nodes=tuple(removed_node_list),
        removed_links_by_colour=tuple(removed_by_colour),
        removed_links_by_support=tuple(removed_by_support),
    )


def connected_components_bfs(pruned: PrunedTopology) -> list[tuple[int, ...]]:
    """Compute connected components of ``pruned`` via our own BFS.

    Args:
        pruned: ``PrunedTopology`` instance.

    Returns:
        List of sorted tuples of router IDs, one per connected component.

    Complexity:
        O(|V_active| + |E_active|).
    """
    if not pruned.active_nodes:
        return []

    adj: dict[int, list[int]] = {u: [] for u in pruned.active_nodes}
    for link in pruned.active_links:
        adj[link.u].append(link.v)
        adj[link.v].append(link.u)

    visited: set[int] = set()
    components: list[tuple[int, ...]] = []
    for start in pruned.active_nodes:
        if start in visited:
            continue
        comp: list[int] = []
        queue: deque[int] = deque([start])
        visited.add(start)
        while queue:
            curr = queue.popleft()
            comp.append(curr)
            for nbr in adj[curr]:
                if nbr not in visited:
                    visited.add(nbr)
                    queue.append(nbr)
        components.append(tuple(sorted(comp)))
    return components
