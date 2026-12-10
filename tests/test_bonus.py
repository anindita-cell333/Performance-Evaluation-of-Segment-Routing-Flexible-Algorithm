"""Tests for bonus modules B1 (segment lists), B2 (link failures), and B3 (GML loader)."""

from __future__ import annotations

import pytest

from flexalgo.fad import get_active_fads
from flexalgo.failures import evaluate_single_link_failures
from flexalgo.metrics import evaluate_topology
from flexalgo.segments import (
    count_algo0_shortest_paths,
    encode_path_algo0,
    evaluate_segment_savings,
    verify_strict_forwarding,
)
from flexalgo.topology import Link, Topology, generate_waxman_topology
from flexalgo.zoo import EMBEDDED_SAMPLE_GML, parse_gml_to_topology


def test_b1_segment_list_encoding_and_ecmp_verification(baseline_6node: Topology) -> None:
    """Verify strict Algo-0 segment-list encoding and ECMP forwarding verification."""
    fads = get_active_fads(2)
    res = evaluate_topology(baseline_6node, fads)
    algo0_spf = res.spf_results[0]
    flex128_spf = res.spf_results[128]
    sp_counts = count_algo0_shortest_paths(baseline_6node, algo0_spf)
    link_lookup = {
        k: v.igp_cost for k, v in baseline_6node.link_lookup().items()
    }

    # Check every path in Algo 128 passes strict forwarding simulation with zero ECMP drift.
    for src in flex128_spf.active_nodes:
        for _dst, path in flex128_spf.paths[src].items():
            enc = encode_path_algo0(
                path=path,
                algo_id=128,
                link_lookup=link_lookup,
                algo0_spf=algo0_spf,
                sp_counts=sp_counts,
                sid_table=res.sid_table,
            )
            assert enc.algo0_list_len >= 1
            assert enc.sids_saved == enc.algo0_list_len - 1
            assert verify_strict_forwarding(
                baseline_6node, algo0_spf, enc.segment_list, path
            )

    # Path 0 -> 4 -> 3 is NOT shortest in Algo 0 (0->5->3 has cost 4 vs 20), so it needs >= 2 SIDs.
    enc_0_3 = encode_path_algo0(
        path=(0, 4, 3),
        algo_id=128,
        link_lookup=link_lookup,
        algo0_spf=algo0_spf,
        sp_counts=sp_counts,
        sid_table=res.sid_table,
    )
    assert enc_0_3.algo0_list_len >= 2
    assert enc_0_3.sids_saved >= 1

    # Explicit ECMP ambiguity test: in a diamond 0-1-3 and 0-2-3 with equal cost 5 each,
    # forcing path (0, 1, 3) cannot use a single Node-SID(3) because of ECMP; needs 2 SIDs.
    diamond = Topology(
        routers=[0, 1, 2, 3],
        links=[
            Link(0, 1, 5, 1.0),
            Link(1, 3, 5, 1.0),
            Link(0, 2, 5, 5.0),
            Link(2, 3, 5, 5.0),
        ],
        support_flags={0: frozenset({0, 1, 2, 3}), 128: frozenset({0, 1, 2, 3})},
    )
    d_res = evaluate_topology(diamond, get_active_fads(1))
    d_counts = count_algo0_shortest_paths(diamond, d_res.spf_results[0])
    d_costs = {k: v.igp_cost for k, v in diamond.link_lookup().items()}
    enc_ecmp = encode_path_algo0(
        path=(0, 1, 3),
        algo_id=128,
        link_lookup=d_costs,
        algo0_spf=d_res.spf_results[0],
        sp_counts=d_counts,
        sid_table=d_res.sid_table,
    )
    assert enc_ecmp.algo0_list_len == 2
    assert verify_strict_forwarding(diamond, d_res.spf_results[0], enc_ecmp.segment_list, (0, 1, 3))

    # Explicit Adj-SID test: direct edge (0, 1) has high IGP cost 15 (vs 0->2->1 cost 4)
    # so Node-SID(1) would follow 0->2->1; Flex-Algo low-delay path (0, 1) requires Adj-SID.
    triangle = Topology(
        routers=[0, 1, 2],
        links=[
            Link(0, 1, 15, 1.0),
            Link(0, 2, 2, 10.0),
            Link(2, 1, 2, 10.0),
        ],
        support_flags={0: frozenset({0, 1, 2}), 128: frozenset({0, 1, 2})},
    )
    t_res = evaluate_topology(triangle, get_active_fads(1))
    t_counts = count_algo0_shortest_paths(triangle, t_res.spf_results[0])
    t_costs = {k: v.igp_cost for k, v in triangle.link_lookup().items()}
    enc_adj = encode_path_algo0(
        path=(0, 1),
        algo_id=128,
        link_lookup=t_costs,
        algo0_spf=t_res.spf_results[0],
        sp_counts=t_counts,
        sid_table=t_res.sid_table,
    )
    assert enc_adj.num_adj_sids == 1
    assert verify_strict_forwarding(triangle, t_res.spf_results[0], enc_adj.segment_list, (0, 1))

    # Summary helper on Waxman topology
    w_topo = generate_waxman_topology(num_routers=15, excluded_pct=0.15, support_pct=1.0, seed=31)
    w_res = evaluate_topology(w_topo, get_active_fads(1))
    seg_sum = evaluate_segment_savings(
        w_topo, w_res.spf_results[0], w_res.spf_results[128], w_res.sid_table
    )
    assert seg_sum.num_paths == 15 * 14
    assert seg_sum.mean_sids_saved >= 0.0


def test_b2_single_link_failure_analysis() -> None:
    """Verify single-link failure detects reachability drop on bridge links."""
    # Graph with a bridge (1, 2): failing (1, 2) splits {0,1} and {2,3}.
    topo = Topology(
        routers=[0, 1, 2, 3],
        links=[
            Link(0, 1, 5, 1.0),
            Link(1, 2, 5, 1.0),
            Link(2, 3, 5, 1.0),
        ],
        support_flags={0: frozenset({0, 1, 2, 3}), 128: frozenset({0, 1, 2, 3})},
    )
    summaries = evaluate_single_link_failures(topo, get_active_fads(1))
    s0 = summaries[0]
    assert s0.num_links_tested == 3
    assert s0.baseline_reach_participants_pct == pytest.approx(100.0)
    # Failing (1, 2) leaves 2 components of size 2 -> 4/12 = 33.33% reachability -> 66.67% loss.
    assert s0.max_loss_participants_pct == pytest.approx(66.666667, rel=1e-4)
    assert s0.max_components_post == 2


def test_b3_embedded_gml_loader() -> None:
    """Verify pure-Python GML parser and Haversine delay mapping on offline sample."""
    topo = parse_gml_to_topology(
        EMBEDDED_SAMPLE_GML,
        excluded_pct=0.15,
        support_pct=1.0,
        seed=55,
        cost_mode="geo",
        source_name="embedded_sample",
    )
    assert topo.num_routers == 11
    assert topo.num_links == 15
    assert topo.metadata["source"] == "embedded_sample"
    res = evaluate_topology(topo, get_active_fads(2))
    assert res.algo_metrics[0].reachability_participants_pct == pytest.approx(100.0)
