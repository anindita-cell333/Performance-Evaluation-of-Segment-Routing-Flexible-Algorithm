"""Tests for SID uniqueness, LFIB state conventions, and SPF run counts."""

from __future__ import annotations

from flexalgo.fad import get_active_fads
from flexalgo.metrics import evaluate_topology
from flexalgo.sid import allocate_sids
from flexalgo.topology import generate_waxman_topology


def test_sid_uniqueness_and_unsupported_exclusion() -> None:
    """Every (router, supported algo) receives a unique Prefix-SID; unsupported gets none."""
    topo = generate_waxman_topology(num_routers=20, excluded_pct=0.15, support_pct=0.50, seed=9)
    fads = get_active_fads(4)
    sid_table = allocate_sids(topo, fads)

    labels = list(sid_table.prefix_sids.values())
    assert len(labels) == len(set(labels))
    assert set(labels).isdisjoint(set(sid_table.adj_sids.values()))

    for r in topo.routers:
        for fad in fads:
            if topo.supports(r, fad.algo_id):
                sid = sid_table.get_prefix_sid(r, fad.algo_id)
                assert sid >= 16000
            else:
                assert (r, fad.algo_id) not in sid_table.prefix_sids


def test_lfib_growth_and_spf_formula_invariant() -> None:
    """SPF runs equal 1 + supported flex algos; LFIB is non-decreasing with #algos."""
    topo = generate_waxman_topology(num_routers=20, excluded_pct=0.15, support_pct=0.75, seed=14)
    prev_total_lfib = -1.0

    for k in (0, 1, 2, 4):
        fads = get_active_fads(k)
        res = evaluate_topology(topo, fads)
        for r, st in res.state_report.per_router.items():
            expected_spf = 1 + sum(
                1 for fad in fads if fad.algo_id != 0 and topo.supports(r, fad.algo_id)
            )
            assert st.spf_runs == expected_spf
            # Unsupported algorithms contribute strictly zero LFIB entries.
            for fad in fads:
                if not topo.supports(r, fad.algo_id):
                    assert st.per_algo_prefix_entries[fad.algo_id] == 0
            # Self and unreachable entries are excluded -> strictly < P per algo.
            for fad in fads:
                p_count = len(topo.participants(fad.algo_id))
                assert st.per_algo_prefix_entries[fad.algo_id] <= max(0, p_count - 1)

        assert res.state_report.mean_total_lfib >= prev_total_lfib
        prev_total_lfib = res.state_report.mean_total_lfib
