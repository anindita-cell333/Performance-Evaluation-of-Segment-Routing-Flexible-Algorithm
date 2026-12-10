"""Bonus B1: Minimum strict Algo-0 segment-list encoding and forwarding verifier."""

from __future__ import annotations

from dataclasses import dataclass

from flexalgo.fad import DEFAULT_ALGO_ID
from flexalgo.sid import SidTable
from flexalgo.spf import METRIC_EPS, SpfResult
from flexalgo.topology import Topology


@dataclass(frozen=True)
class SegmentItem:
    """Single SR-MPLS label in an encoded Algorithm-0 segment list.

    Args:
        kind: Either ``"node"`` (Algo-0 Prefix-SID) or ``"adj"`` (Adjacency-SID).
        label: MPLS label from ``SidTable``.
        router_id: Target router ID for ``"node"`` segments, or ``next_hop`` for ``"adj"``.
        from_router: Source router for ``"adj"`` segments (None for ``"node"``).

    Complexity:
        O(1).
    """

    kind: str
    label: int
    router_id: int
    from_router: int | None = None


@dataclass(frozen=True)
class PathEncodingResult:
    """Encoded Algorithm-0 segment list for a Flex-Algo path.

    Args:
        algo_id: Flex-Algo ID that produced ``path``.
        src: Ingress router ID.
        dst: Egress router ID.
        path: Sequence of router IDs ``(src, ..., dst)``.
        segment_list: Tuple of ``SegmentItem`` entries using Algo-0 SIDs only.
        algo0_list_len: Number of SIDs required with Algo-0 encoding.
        flex_list_len: Always 1 (single Flex-Algo Prefix-SID).
        sids_saved: ``algo0_list_len - 1``.
        num_node_sids: Count of Algo-0 Node-SIDs in ``segment_list``.
        num_adj_sids: Count of Adjacency-SIDs in ``segment_list``.

    Complexity:
        O(1).
    """

    algo_id: int
    src: int
    dst: int
    path: tuple[int, ...]
    segment_list: tuple[SegmentItem, ...]
    algo0_list_len: int
    flex_list_len: int
    sids_saved: int
    num_node_sids: int
    num_adj_sids: int


def count_algo0_shortest_paths(
    topology: Topology,
    algo0_spf: SpfResult,
) -> dict[int, dict[int, int]]:
    """Count distinct Algo-0 shortest paths between all pairs via DAG dynamic programming.

    Args:
        topology: Base SR-MPLS ``Topology``.
        algo0_spf: ``SpfResult`` for Algorithm 0.

    Returns:
        Nested dict ``sp_counts[u][v]`` giving the number of equal-cost shortest paths
        from ``u`` to ``v`` in Algorithm 0.

    Complexity:
        O(N * (N log N + |E|)).
    """
    adj: dict[int, list[tuple[int, int]]] = {u: [] for u in topology.routers}
    for link in topology.links:
        adj[link.u].append((link.v, link.igp_cost))
        adj[link.v].append((link.u, link.igp_cost))

    sp_counts: dict[int, dict[int, int]] = {}
    for src in topology.routers:
        dist = algo0_spf.distances[src]
        counts: dict[int, int] = {u: 0 for u in dist}
        counts[src] = 1
        # Process nodes in increasing shortest-path distance order (DAG topological order).
        ordered = sorted(dist.keys(), key=lambda node: (dist[node], node))
        for u in ordered:
            c_u = counts[u]
            if c_u == 0:
                continue
            for v, w in adj[u]:
                if v in dist and abs((dist[u] + float(w)) - dist[v]) <= METRIC_EPS:
                    counts[v] += c_u
        sp_counts[src] = counts
    return sp_counts


def encode_path_algo0(
    path: tuple[int, ...],
    algo_id: int,
    link_lookup: dict[tuple[int, int], int],
    algo0_spf: SpfResult,
    sp_counts: dict[int, dict[int, int]],
    sid_table: SidTable,
) -> PathEncodingResult:
    """Encode ``path`` into the minimum strict segment list using Algorithm-0 SIDs.

    Algorithm:
        Starting at index ``i = 0``, find the farthest ``j > i`` such that the subpath
        ``path[i..j]`` has total IGP cost equal to ``dist_0(path[i], path[j])`` AND
        ``sp_counts[path[i]][path[j]] == 1`` (unique shortest path in Algo 0).
        If found, append ``Node-SID(path[j], algo=0)`` and jump ``i = j``.
        Otherwise, append ``Adj-SID(path[i] -> path[i+1])`` and step ``i = i + 1``.

    Args:
        path: Desired router sequence ``(v_0, ..., v_k)`` with ``k >= 1``.
        algo_id: Source Flex-Algo ID.
        link_lookup: Map ``(u, v) -> igp_cost`` for base topology links.
        algo0_spf: ``SpfResult`` for Algorithm 0.
        sp_counts: Shortest-path counts from ``count_algo0_shortest_paths``.
        sid_table: Allocated ``SidTable``.

    Returns:
        ``PathEncodingResult`` with segment list and SID savings.

    Complexity:
        O(k^2) where k is path hop count.
    """
    if len(path) < 2:
        raise ValueError(f"Path must have at least 2 routers, got {path}")

    segments: list[SegmentItem] = []
    i = 0
    k = len(path) - 1
    while i < k:
        chosen_j: int | None = None
        sub_cost = 0
        # Precompute cumulative subpath IGP costs from path[i] forward.
        cum_costs: dict[int, int] = {}
        for j in range(i + 1, k + 1):
            sub_cost += link_lookup[(path[j - 1], path[j])]
            cum_costs[j] = sub_cost

        for j in range(k, i, -1):
            u = path[i]
            v = path[j]
            if v not in algo0_spf.distances[u]:
                continue
            d0 = algo0_spf.distances[u][v]
            if abs(float(cum_costs[j]) - d0) <= METRIC_EPS and sp_counts[u][v] == 1:
                chosen_j = j
                break

        if chosen_j is not None:
            target = path[chosen_j]
            segments.append(
                SegmentItem(
                    kind="node",
                    label=sid_table.get_prefix_sid(target, DEFAULT_ALGO_ID),
                    router_id=target,
                    from_router=None,
                )
            )
            i = chosen_j
        else:
            u = path[i]
            v = path[i + 1]
            segments.append(
                SegmentItem(
                    kind="adj",
                    label=sid_table.get_adj_sid(u, v),
                    router_id=v,
                    from_router=u,
                )
            )
            i += 1

    num_node = sum(1 for s in segments if s.kind == "node")
    num_adj = sum(1 for s in segments if s.kind == "adj")
    return PathEncodingResult(
        algo_id=algo_id,
        src=path[0],
        dst=path[-1],
        path=path,
        segment_list=tuple(segments),
        algo0_list_len=len(segments),
        flex_list_len=1,
        sids_saved=len(segments) - 1,
        num_node_sids=num_node,
        num_adj_sids=num_adj,
    )


def verify_strict_forwarding(
    topology: Topology,
    algo0_spf: SpfResult,
    segment_list: tuple[SegmentItem, ...],
    expected_path: tuple[int, ...],
) -> bool:
    """Verify by packet-forwarding simulation (including ECMP) that ``segment_list`` follows ``expected_path``.

    Args:
        topology: Base SR-MPLS ``Topology``.
        algo0_spf: ``SpfResult`` for Algorithm 0.
        segment_list: Encoded list of ``SegmentItem`` entries.
        expected_path: Intended exact router path.

    Returns:
        True iff ALL possible ECMP-expanded forwarding paths equal ``expected_path``.

    Complexity:
        O(|segment_list| * (|V| + |E|)) on unique paths.
    """
    adj: dict[int, list[tuple[int, int]]] = {u: [] for u in topology.routers}
    for link in topology.links:
        adj[link.u].append((link.v, link.igp_cost))
        adj[link.v].append((link.u, link.igp_cost))

    def _ecmp_paths_algo0(u: int, target: int) -> list[tuple[int, ...]]:
        dist_from_u = algo0_spf.distances[u]
        if target not in dist_from_u:
            return []
        # Walk forward only along edges on shortest paths from u toward target.
        dist_from_target = algo0_spf.distances[target]
        total_d = dist_from_u[target]
        results: list[tuple[int, ...]] = []

        def _dfs(curr: int, acc: list[int]) -> None:
            if len(results) > 8:  # Early cap: >1 path already proves ECMP ambiguity.
                return
            if curr == target:
                results.append(tuple(acc))
                return
            for nxt, w in sorted(adj[curr]):
                if (
                    abs((dist_from_u[curr] + float(w)) - dist_from_u[nxt]) <= METRIC_EPS
                    and abs(dist_from_u[nxt] + dist_from_target[nxt] - total_d) <= METRIC_EPS
                ):
                    acc.append(nxt)
                    _dfs(nxt, acc)
                    acc.pop()

        _dfs(u, [u])
        return results

    active_paths: list[tuple[int, ...]] = [(expected_path[0],)]
    link_set = {link.endpoints for link in topology.links}

    for seg in segment_list:
        next_active: list[tuple[int, ...]] = []
        for prefix in active_paths:
            curr = prefix[-1]
            if seg.kind == "adj":
                edge = (min(curr, seg.router_id), max(curr, seg.router_id))
                if seg.from_router != curr or edge not in link_set:
                    return False
                next_active.append((*prefix, seg.router_id))
            else:
                subpaths = _ecmp_paths_algo0(curr, seg.router_id)
                if len(subpaths) != 1:
                    return False
                sub = subpaths[0]
                next_active.append((*prefix, *sub[1:]))
        active_paths = next_active

    return len(active_paths) == 1 and active_paths[0] == expected_path


@dataclass(frozen=True)
class SegmentSavingsSummary:
    """Aggregated segment-list savings across all reachable paths of one Flex-Algo.

    Args:
        algo_id: Flex-Algo ID.
        num_paths: Number of reachable pairs evaluated.
        mean_algo0_sids: Average Algo-0 segment list length.
        max_algo0_sids: Maximum Algo-0 segment list length observed.
        mean_sids_saved: Average ``algo0_list_len - 1``.
        pct_paths_needing_multi_sid: Percentage of paths with ``algo0_list_len > 1``.
        mean_adj_sids: Average count of Adjacency-SIDs in Algo-0 encodings.

    Complexity:
        O(1).
    """

    algo_id: int
    num_paths: int
    mean_algo0_sids: float
    max_algo0_sids: int
    mean_sids_saved: float
    pct_paths_needing_multi_sid: float
    mean_adj_sids: float


def evaluate_segment_savings(
    topology: Topology,
    algo0_spf: SpfResult,
    flex_spf: SpfResult,
    sid_table: SidTable,
) -> SegmentSavingsSummary:
    """Compute segment-list length and SID savings for all paths in ``flex_spf``.

    Args:
        topology: Base SR-MPLS ``Topology``.
        algo0_spf: ``SpfResult`` for Algorithm 0.
        flex_spf: ``SpfResult`` for a Flex-Algo (``algo_id >= 128``).
        sid_table: Allocated ``SidTable``.

    Returns:
        ``SegmentSavingsSummary`` for ``flex_spf.algo_id``.

    Complexity:
        O(N * (N log N + |E|) + P^2 * k^2).
    """
    link_cost_lookup: dict[tuple[int, int], int] = {}
    for link in topology.links:
        link_cost_lookup[(link.u, link.v)] = link.igp_cost
        link_cost_lookup[(link.v, link.u)] = link.igp_cost

    sp_counts = count_algo0_shortest_paths(topology, algo0_spf)

    lengths: list[int] = []
    adj_counts: list[int] = []
    for src in flex_spf.active_nodes:
        for _dst, path in flex_spf.paths.get(src, {}).items():
            enc = encode_path_algo0(
                path=path,
                algo_id=flex_spf.algo_id,
                link_lookup=link_cost_lookup,
                algo0_spf=algo0_spf,
                sp_counts=sp_counts,
                sid_table=sid_table,
            )
            lengths.append(enc.algo0_list_len)
            adj_counts.append(enc.num_adj_sids)

    if not lengths:
        return SegmentSavingsSummary(
            algo_id=flex_spf.algo_id,
            num_paths=0,
            mean_algo0_sids=0.0,
            max_algo0_sids=0,
            mean_sids_saved=0.0,
            pct_paths_needing_multi_sid=0.0,
            mean_adj_sids=0.0,
        )

    n_paths = len(lengths)
    mean_len = sum(lengths) / n_paths
    multi_pct = (sum(1 for x in lengths if x > 1) / n_paths) * 100.0
    return SegmentSavingsSummary(
        algo_id=flex_spf.algo_id,
        num_paths=n_paths,
        mean_algo0_sids=mean_len,
        max_algo0_sids=max(lengths),
        mean_sids_saved=mean_len - 1.0,
        pct_paths_needing_multi_sid=multi_pct,
        mean_adj_sids=sum(adj_counts) / n_paths,
    )
