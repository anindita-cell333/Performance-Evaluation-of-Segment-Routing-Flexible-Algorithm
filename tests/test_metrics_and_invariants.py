"""Tests for protocol sanity invariants, delay reduction signs, and stats CI."""

from __future__ import annotations

import math

import pytest

from flexalgo.fad import get_active_fads
from flexalgo.metrics import evaluate_topology
from flexalgo.stats import summarize_samples
from flexalgo.topology import generate_waxman_topology


def test_zero_exclusion_full_support_invariants() -> None:
    """With 0% excluded and 100% support:
    - IGP-metric Flex-Algo (129, 131) equals Algo-0 paths identically.
    - Delay-metric Flex-Algo (128, 130) achieves path delay <= Algo-0 delay for every pair.
    """
    topo = generate_waxman_topology(num_routers=20, excluded_pct=0.0, support_pct=1.0, seed=21)
    res = evaluate_topology(topo, get_active_fads(4))

    spf0 = res.spf_results[0]
    for igp_algo in (129, 131):
        spfx = res.spf_results[igp_algo]
        assert spfx.paths == spf0.paths
        assert res.algo_metrics[igp_algo].mean_delay_reduction_pct == pytest.approx(0.0, abs=1e-9)

    for delay_algo in (128, 130):
        spfd = res.spf_results[delay_algo]
        for u in topo.routers:
            for v in spf0.paths[u]:
                assert spfd.path_delays[u][v] <= spf0.path_delays[u][v] + 1e-6
        assert res.algo_metrics[delay_algo].mean_delay_reduction_pct >= 0.0
        assert res.algo_metrics[delay_algo].reachability_participants_pct == pytest.approx(100.0)
        assert res.algo_metrics[delay_algo].reachability_network_pct == pytest.approx(100.0)


def test_reachability_monotonic_in_strictness_on_average() -> None:
    """Reachability among participants is non-increasing with exclusion strictness on average."""
    fads = get_active_fads(2)
    avgs = []
    for excl in (0.0, 0.15, 0.30):
        vals = []
        for s in range(10):
            topo = generate_waxman_topology(
                num_routers=20, excluded_pct=excl, support_pct=1.0, seed=100 + s
            )
            res = evaluate_topology(topo, fads)
            vals.append(res.algo_metrics[128].reachability_participants_pct)
        avgs.append(sum(vals) / len(vals))
    assert avgs[0] >= avgs[1] >= avgs[2]


def test_stats_ci_calculation() -> None:
    """Verify sample std and t-distribution 95% CI calculation."""
    s = summarize_samples([10.0, 12.0, 14.0, 16.0, 18.0])
    assert s.n == 5
    assert s.mean == pytest.approx(14.0)
    assert s.std == pytest.approx(math.sqrt(10.0))
    # t_{0.975, df=4} = 2.776445105...
    expected_ci = 2.776445105 * math.sqrt(10.0) / math.sqrt(5.0)
    assert s.ci95_half == pytest.approx(expected_ci, rel=1e-5)

    single = summarize_samples([7.5])
    assert single.ci95_half == 0.0
    assert single.std == 0.0
