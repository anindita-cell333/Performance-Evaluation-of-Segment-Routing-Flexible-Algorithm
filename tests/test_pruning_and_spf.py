"""Tests for topology pruning, hand-checkable 6-node paths, partitions, and Bellman-Ford cross-check."""

from __future__ import annotations

from flexalgo.fad import get_active_fads, get_fad
from flexalgo.metrics import evaluate_topology
from flexalgo.pruning import connected_components_bfs, prune_topology
from flexalgo.spf import METRIC_EPS, compute_all_spf
from flexalgo.topology import Link, Topology, generate_waxman_topology


def _bellman_ford_all_pairs(
    active_nodes: tuple[int, ...],
    active_links: tuple[Link, ...],
    metric_type: str,
) -> tuple[dict[int, dict[int, float]], dict[int, dict[int, tuple[int, ...]]]]:
    """Independent brute-force Bellman-Ford shortest-path solver (no NetworkX).

    Used purely in tests as an independent oracle to cross-check ``spf.py``.
    Breaks equal-metric ties by lexicographically smallest path tuple (lowest next-hop ID).
    """
    adj: dict[int, list[tuple[int, float]]] = {u: [] for u in active_nodes}
    for link in active_links:
        w = float(link.igp_cost) if metric_type == "igp_cost" else float(link.delay)
        adj[link.u].append((link.v, w))
        adj[link.v].append((link.u, w))

    all_dist: dict[int, dict[int, float]] = {}
    all_paths: dict[int, dict[int, tuple[int, ...]]] = {}

    for src in active_nodes:
        dist: dict[int, float] = {u: float("inf") for u in active_nodes}
        best_path: dict[int, tuple[int, ...]] = {}
        dist[src] = 0.0
        best_path[src] = (src,)

        for _ in range(len(active_nodes) - 1):
            updated = False
            for u in active_nodes:
                if dist[u] == float("inf"):
                    continue
                for v, w in adj[u]:
                    cand_d = dist[u] + w
                    cand_p = (*best_path[u], v)
                    if cand_d < dist[v] - METRIC_EPS:
                        dist[v] = cand_d
                        best_path[v] = cand_p
                        updated = True
                    elif abs(cand_d - dist[v]) <= METRIC_EPS:
                        if v not in best_path or cand_p < best_path[v]:
                            dist[v] = min(dist[v], cand_d)
                            best_path[v] = cand_p
                            updated = True
            if not updated:
                break

        all_dist[src] = {u: d for u, d in dist.items() if d < float("inf")}
        all_paths[src] = {u: p for u, p in best_path.items() if u != src}
    return all_dist, all_paths


def test_hand_checkable_6node_baseline(baseline_6node: Topology, two_flex_fads) -> None:
    """Exact verification against hand-calculated paths, SIDs, LFIB, and SPF counts."""
    res = evaluate_topology(baseline_6node, two_flex_fads)

    # Pruning verification: Algo 128 excludes router 5 and red link (0, 5) and (5, 3).
    p128 = res.pruned_topologies[128]
    assert p128.active_nodes == (0, 1, 2, 3, 4)
    assert p128.removed_nodes == (5,)
    assert {(e.u, e.v) for e in p128.removed_links_by_support} == {(0, 5), (3, 5)}

    # Algo 129 includes router 5 (all support) but excludes red link (0, 5).
    p129 = res.pruned_topologies[129]
    assert p129.active_nodes == (0, 1, 2, 3, 4, 5)
    assert {(e.u, e.v) for e in p129.removed_links_by_colour} == {(0, 5)}

    # Exact shortest paths for 0 -> 3 and 0 -> 2:
    assert res.spf_results[0].paths[0][3] == (0, 5, 3)
    assert res.spf_results[0].path_costs[0][3] == 4
    assert res.spf_results[0].path_delays[0][3] == 2.0

    assert res.spf_results[128].paths[0][3] == (0, 4, 3)
    assert res.spf_results[128].path_costs[0][3] == 20
    assert res.spf_results[128].path_delays[0][3] == 4.0

    assert res.spf_results[129].paths[0][3] == (0, 1, 2, 3)
    assert res.spf_results[129].path_costs[0][3] == 6
    assert res.spf_results[129].path_delays[0][3] == 30.0

    assert res.spf_results[0].paths[0][2] == (0, 1, 2)
    assert res.spf_results[128].paths[0][2] == (0, 4, 3, 2)
    assert res.spf_results[128].path_delays[0][2] == 14.0

    # Exact LFIB & SPF checks:
    # Router 5 supports Algo 0 (5 remote peers) and Algo 129 (5 remote peers) -> 10 prefix entries.
    st5 = res.state_report.per_router[5]
    assert st5.spf_runs == 2
    assert st5.per_algo_prefix_entries == {0: 5, 128: 0, 129: 5}
    assert st5.prefix_lfib_entries == 10
    assert st5.adj_lfib_entries == 2  # links (0, 5) and (3, 5)
    assert st5.total_lfib_entries == 12

    # Router 0 supports all 3 algos: 5 + 4 + 5 = 14 prefix entries, 3 adj entries.
    st0 = res.state_report.per_router[0]
    assert st0.spf_runs == 3
    assert st0.per_algo_prefix_entries == {0: 5, 128: 4, 129: 5}
    assert st0.prefix_lfib_entries == 14
    assert st0.adj_lfib_entries == 3


def test_known_partition_and_reachability_denominators() -> None:
    """Verify partition detection when an unsupported bridge router splits an algorithm."""
    # Linear bridge: 0 - 1 - 2 - 3 where router 1 does NOT support Algo 128.
    topo = Topology(
        routers=[0, 1, 2, 3],
        links=[
            Link(0, 1, igp_cost=5, delay=2.0),
            Link(1, 2, igp_cost=5, delay=2.0),
            Link(2, 3, igp_cost=5, delay=2.0),
        ],
        support_flags={
            0: frozenset({0, 1, 2, 3}),
            128: frozenset({0, 2, 3}),  # Removing router 1 isolates {0} from {2, 3}!
        },
    )
    res = evaluate_topology(topo, get_active_fads(1))
    m128 = res.algo_metrics[128]
    # Active nodes = {0, 2, 3} -> P=3 -> P*(P-1) = 6; only (2,3) and (3,2) reachable -> 2 pairs.
    assert m128.num_participants == 3
    assert m128.num_components == 2
    assert m128.reachable_pairs == 2
    assert abs(m128.reachability_participants_pct - (2.0 / 6.0 * 100.0)) < 1e-6
    # Network-wide denominator N*(N-1) = 12 -> 2 / 12 = 16.6667%.
    assert abs(m128.reachability_network_pct - (2.0 / 12.0 * 100.0)) < 1e-6


def test_deterministic_tie_breaking_and_bellman_ford_crosscheck() -> None:
    """Cross-check SPF paths and LFIB counts against an independent Bellman-Ford solver."""
    # 1) Equal-cost diamond tie-breaker test: 0 -> 1 -> 3 vs 0 -> 2 -> 3 must pick 0 -> 1 -> 3.
    diamond = Topology(
        routers=[0, 1, 2, 3],
        links=[
            Link(0, 1, igp_cost=5, delay=5.0),
            Link(1, 3, igp_cost=5, delay=5.0),
            Link(0, 2, igp_cost=5, delay=5.0),
            Link(2, 3, igp_cost=5, delay=5.0),
        ],
        support_flags={0: frozenset({0, 1, 2, 3})},
    )
    spf_d = compute_all_spf(prune_topology(diamond, get_fad(0)))
    assert spf_d.paths[0][3] == (0, 1, 3)

    # 2) Cross-check 30+ paths and 3 routers' LFIB counts across random topologies.
    fads = get_active_fads(2)
    topo = generate_waxman_topology(num_routers=20, excluded_pct=0.15, support_pct=0.75, seed=77)
    res = evaluate_topology(topo, fads)

    checked_paths = 0
    for fad in fads:
        pruned = prune_topology(topo, fad)
        bf_dist, bf_paths = _bellman_ford_all_pairs(
            pruned.active_nodes, pruned.active_links, fad.metric_type
        )
        nx_spf = res.spf_results[fad.algo_id]
        comps = connected_components_bfs(pruned)
        expected_reach = sum(len(c) * (len(c) - 1) for c in comps)
        actual_reach = sum(len(nx_spf.paths[u]) for u in pruned.active_nodes)
        assert actual_reach == expected_reach

        for u in pruned.active_nodes[:5]:
            for v, p in nx_spf.paths[u].items():
                assert abs(nx_spf.distances[u][v] - bf_dist[u][v]) <= 1e-6
                assert p == bf_paths[u][v]
                checked_paths += 1

    assert checked_paths >= 30

    # Cross-check LFIB counts of 3 routers against independent Bellman-Ford reachable sets.
    for router_id in (0, 5, 12):
        expected_prefix_entries = 0
        for fad in fads:
            if not topo.supports(router_id, fad.algo_id):
                continue
            pruned = prune_topology(topo, fad)
            _, bf_paths = _bellman_ford_all_pairs(
                pruned.active_nodes, pruned.active_links, fad.metric_type
            )
            expected_prefix_entries += len(bf_paths[router_id])
        assert res.state_report.per_router[router_id].prefix_lfib_entries == expected_prefix_entries
