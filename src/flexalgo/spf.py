"""SPF computation module — the ONLY module permitted to import NetworkX.

Compliance with the NetworkX rule:
    NetworkX is imported ONLY here and used exclusively for ``nx.single_source_dijkstra``
    on the already-pruned ``PrunedTopology``. Topology creation, pruning, deterministic
    lowest-next-hop tie-breaking path reconstruction, delay/cost summation, SID
    allocation, and LFIB/SPF counting are implemented in our own code.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

import networkx as nx

from flexalgo.pruning import PrunedTopology
from flexalgo.topology import Link

METRIC_EPS: float = 1e-9


@dataclass(frozen=True)
class SpfResult:
    """All-pairs SPF output for one algorithm on its pruned topology.

    Args:
        algo_id: Algorithm identifier.
        metric_type: Metric used for SPF ("igp_cost" or "delay").
        active_nodes: Tuple of participating router IDs.
        distances: Nested map ``src -> dst -> metric_distance``.
        paths: Nested map ``src -> dst -> tuple[int, ...]`` for reachable pairs (``src != dst``).
        next_hops: Nested map ``src -> dst -> int`` next-hop router ID for ``src != dst``.
        path_delays: Nested map ``src -> dst -> float`` actual path delay in ms.
        path_costs: Nested map ``src -> dst -> int`` actual path IGP cost.
        spf_runs: Map ``router_id -> int`` counting actual Dijkstra invocations per router.

    Complexity:
        O(V^2) storage in worst case.
    """

    algo_id: int
    metric_type: str
    active_nodes: tuple[int, ...]
    distances: dict[int, dict[int, float]]
    paths: dict[int, dict[int, tuple[int, ...]]]
    next_hops: dict[int, dict[int, int]]
    path_delays: dict[int, dict[int, float]]
    path_costs: dict[int, dict[int, int]]
    spf_runs: dict[int, int]


def _reconstruct_lowest_nexthop_paths(
    src: int,
    active_nodes: tuple[int, ...],
    adj: dict[int, list[tuple[int, float]]],
    dist: dict[int, float],
) -> dict[int, tuple[int, ...]]:
    """Reconstruct deterministic shortest paths breaking ties by lowest next-hop ID.

    Given shortest-path distances ``dist`` from ``src``, builds the shortest-path DAG
    and selects, for each reachable ``dst != src``, the lexicographically smallest
    node sequence ``(src, h1, h2, ..., dst)`` by choosing the minimum-ID outgoing
    DAG neighbor capable of reaching ``dst``.

    Args:
        src: Root router ID.
        active_nodes: Active routers in the pruned topology.
        adj: Adjacency list ``u -> [(v, weight), ...]`` sorted by ``v``.
        dist: Shortest-path distances from ``src`` computed by NetworkX Dijkstra.

    Returns:
        Dictionary ``dst -> path tuple`` for all reachable ``dst != src``.

    Complexity:
        O(V * (V + E)) across all destinations from one source.
    """
    dag_out: dict[int, list[int]] = {u: [] for u in dist}
    dag_rev: dict[int, list[int]] = {u: [] for u in dist}
    for u in dist:
        for v, w in adj[u]:
            if v in dist and w > 0.0 and abs((dist[u] + w) - dist[v]) <= METRIC_EPS:
                dag_out[u].append(v)
                dag_rev[v].append(u)
    for u in dag_out:
        dag_out[u].sort()

    paths: dict[int, tuple[int, ...]] = {}
    for dst in active_nodes:
        if dst == src or dst not in dist:
            continue
        # Reverse BFS from dst on shortest-path DAG marks all nodes on some SP(src, dst).
        can_reach_dst: set[int] = {dst}
        queue: deque[int] = deque([dst])
        while queue:
            curr = queue.popleft()
            for prev_node in dag_rev[curr]:
                if prev_node not in can_reach_dst:
                    can_reach_dst.add(prev_node)
                    queue.append(prev_node)

        path = [src]
        curr = src
        while curr != dst:
            candidates = [nbr for nbr in dag_out[curr] if nbr in can_reach_dst]
            if not candidates:
                raise RuntimeError(
                    f"Shortest-path DAG broken between src={src} and dst={dst} at curr={curr}"
                )
            nxt = candidates[0]  # Sorted ascending -> deterministic lowest next-hop ID.
            path.append(nxt)
            curr = nxt
        paths[dst] = tuple(path)
    return paths


def compute_all_spf(pruned: PrunedTopology) -> SpfResult:
    """Run per-router SPF on an already-pruned topology using NetworkX Dijkstra.

    This function builds a temporary ``nx.Graph`` strictly from ``pruned.active_nodes``
    and ``pruned.active_links``, then invokes ``nx.single_source_dijkstra`` once per
    participating router ``src`` and increments ``spf_runs[src]`` explicitly.

    Args:
        pruned: ``PrunedTopology`` produced by ``prune_topology``.

    Returns:
        ``SpfResult`` containing distances, deterministic paths, next-hops,
        actual path delays/costs, and per-router SPF run counts.

    Complexity:
        O(P * ((P + E_p) log P + P * (P + E_p))) where P = |active_nodes|.
    """
    metric_type = pruned.metric_type
    g = nx.Graph()
    for node in pruned.active_nodes:
        g.add_node(node)

    adj: dict[int, list[tuple[int, float]]] = {u: [] for u in pruned.active_nodes}
    link_map: dict[tuple[int, int], Link] = {}
    for link in pruned.active_links:
        w = float(link.igp_cost) if metric_type == "igp_cost" else float(link.delay)
        g.add_edge(link.u, link.v, weight=w)
        adj[link.u].append((link.v, w))
        adj[link.v].append((link.u, w))
        link_map[(link.u, link.v)] = link
        link_map[(link.v, link.u)] = link

    distances: dict[int, dict[int, float]] = {}
    paths: dict[int, dict[int, tuple[int, ...]]] = {}
    next_hops: dict[int, dict[int, int]] = {}
    path_delays: dict[int, dict[int, float]] = {}
    path_costs: dict[int, dict[int, int]] = {}
    spf_runs: dict[int, int] = {u: 0 for u in pruned.active_nodes}

    for src in pruned.active_nodes:
        # Compliance with NetworkX rule: single_source_dijkstra on pruned graph only.
        dist_map, _ = nx.single_source_dijkstra(g, source=src, weight="weight")
        spf_runs[src] += 1

        dist_float = {int(k): float(v) for k, v in dist_map.items()}
        distances[src] = dist_float

        src_paths = _reconstruct_lowest_nexthop_paths(src, pruned.active_nodes, adj, dist_float)
        paths[src] = src_paths
        next_hops[src] = {dst: path[1] for dst, path in src_paths.items()}

        src_delays: dict[int, float] = {}
        src_costs: dict[int, int] = {}
        for dst, path in src_paths.items():
            total_delay = 0.0
            total_cost = 0
            for idx in range(len(path) - 1):
                edge = link_map[(path[idx], path[idx + 1])]
                total_delay += edge.delay
                total_cost += edge.igp_cost
            src_delays[dst] = round(total_delay, 6)
            src_costs[dst] = total_cost
        path_delays[src] = src_delays
        path_costs[src] = src_costs

    return SpfResult(
        algo_id=pruned.algo_id,
        metric_type=metric_type,
        active_nodes=pruned.active_nodes,
        distances=distances,
        paths=paths,
        next_hops=next_hops,
        path_delays=path_delays,
        path_costs=path_costs,
        spf_runs=spf_runs,
    )
