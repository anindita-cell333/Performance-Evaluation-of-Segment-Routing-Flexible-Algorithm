"""Experiment runner: independent parameter sweeps, bonus runs, and CSV exports."""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd

from flexalgo.fad import DEFAULT_ALGO_ID, get_active_fads
from flexalgo.failures import evaluate_single_link_failures
from flexalgo.metrics import evaluate_topology
from flexalgo.segments import evaluate_segment_savings
from flexalgo.stats import summarize_samples
from flexalgo.topology import Link, Topology, generate_waxman_topology
from flexalgo.zoo import EMBEDDED_SAMPLE_GML, parse_gml_to_topology

MASTER_SEED: int = 20260705
NUM_SEEDS: int = 15

BASELINE_N: int = 20
BASELINE_NUM_ALGOS: int = 2
BASELINE_EXCLUDED_PCT: float = 0.15
BASELINE_SUPPORT_PCT: float = 1.00

SWEEP_NUM_ALGOS_VALUES: tuple[int, ...] = (0, 1, 2, 4)
SWEEP_STRICTNESS_VALUES: tuple[float, ...] = (0.00, 0.05, 0.10, 0.15, 0.20, 0.30)
SWEEP_SUPPORT_VALUES: tuple[float, ...] = (0.40, 0.50, 0.60, 0.75, 0.85, 1.00)

HEATMAP_SUPPORT_VALUES: tuple[float, ...] = (0.50, 0.60, 0.75, 0.85, 1.00)
HEATMAP_EXCLUDED_VALUES: tuple[float, ...] = (0.00, 0.05, 0.15, 0.20, 0.30)


def generate_seed_list(master_seed: int = MASTER_SEED, count: int = NUM_SEEDS) -> list[int]:
    """Generate deterministic per-run integer seeds from ``master_seed``.

    Args:
        master_seed: Fixed master PRNG seed.
        count: Number of run seeds (>= 10).

    Returns:
        List of distinct integer seeds.

    Complexity:
        O(count).
    """
    rng = np.random.default_rng(master_seed)
    seeds: list[int] = []
    seen: set[int] = set()
    while len(seeds) < count:
        candidate = int(rng.integers(10000, 999999))
        if candidate not in seen:
            seen.add(candidate)
            seeds.append(candidate)
    return seeds


def build_validation_6node_topology() -> Topology:
    """Build the deterministic 6-router hand-checkable baseline validation topology.

    Returns:
        Connected 6-router ``Topology`` matching the report's hand calculation.

    Complexity:
        O(1).
    """
    links = [
        Link(0, 1, igp_cost=2, delay=10.0, colour="none"),
        Link(1, 2, igp_cost=2, delay=10.0, colour="none"),
        Link(2, 3, igp_cost=2, delay=10.0, colour="none"),
        Link(0, 4, igp_cost=10, delay=2.0, colour="none"),
        Link(4, 3, igp_cost=10, delay=2.0, colour="none"),
        Link(0, 5, igp_cost=2, delay=1.0, colour="red"),
        Link(5, 3, igp_cost=2, delay=1.0, colour="none"),
        Link(1, 4, igp_cost=5, delay=3.0, colour="blue"),
    ]
    positions = {
        0: (0.1, 0.5),
        1: (0.38, 0.82),
        2: (0.68, 0.82),
        3: (0.9, 0.5),
        4: (0.5, 0.18),
        5: (0.5, 0.5),
    }
    support_flags = {
        0: frozenset({0, 1, 2, 3, 4, 5}),
        128: frozenset({0, 1, 2, 3, 4}),
        129: frozenset({0, 1, 2, 3, 4, 5}),
    }
    return Topology(
        routers=[0, 1, 2, 3, 4, 5],
        links=links,
        positions=positions,
        support_flags=support_flags,
        seed=None,
        metadata={"name": "hand_checkable_6node"},
    )


def _eval_setting_to_rows(
    sweep_name: str,
    seed: int,
    num_routers: int,
    num_flex_algos: int,
    excluded_pct: float,
    support_pct: float,
) -> tuple[list[dict[str, object]], dict[str, object]]:
    """Run one topology evaluation and return (per-algo rows, router-state row)."""
    topo = generate_waxman_topology(
        num_routers=num_routers,
        excluded_pct=excluded_pct,
        support_pct=support_pct,
        seed=seed,
    )
    fads = get_active_fads(num_flex_algos)
    res = evaluate_topology(topo, fads)
    sr = res.state_report

    algo_rows: list[dict[str, object]] = []
    for fad in fads:
        am = res.algo_metrics[fad.algo_id]
        algo_rows.append(
            {
                "sweep_name": sweep_name,
                "seed": seed,
                "num_routers": num_routers,
                "num_links": topo.num_links,
                "avg_degree": round(topo.average_degree, 4),
                "num_flex_algos": num_flex_algos,
                "excluded_pct": excluded_pct,
                "support_pct": support_pct,
                "algo_id": fad.algo_id,
                "metric_type": fad.metric_type,
                "num_participants": am.num_participants,
                "reachable_pairs": am.reachable_pairs,
                "participant_pairs": am.participant_pairs,
                "total_network_pairs": am.total_network_pairs,
                "reachability_participants_pct": am.reachability_participants_pct,
                "reachability_network_pct": am.reachability_network_pct,
                "num_components": am.num_components,
                "comparable_pairs": am.comparable_pairs,
                "mean_delay_ms": am.mean_delay_ms,
                "mean_algo0_delay_ms": am.mean_algo0_delay_ms,
                "mean_delay_reduction_pct": am.mean_delay_reduction_pct,
                "mean_delay_reduction_ms": am.mean_delay_reduction_ms,
                "mean_cost_penalty_pct": am.mean_cost_penalty_pct,
                "mean_prefix_lfib": sr.mean_prefix_lfib,
                "min_prefix_lfib": sr.min_prefix_lfib,
                "max_prefix_lfib": sr.max_prefix_lfib,
                "mean_adj_lfib": sr.mean_adj_lfib,
                "mean_total_lfib": sr.mean_total_lfib,
                "min_total_lfib": sr.min_total_lfib,
                "max_total_lfib": sr.max_total_lfib,
                "mean_spf_runs": sr.mean_spf_runs,
                "min_spf_runs": sr.min_spf_runs,
                "max_spf_runs": sr.max_spf_runs,
            }
        )

    state_row = {
        "sweep_name": sweep_name,
        "seed": seed,
        "num_routers": num_routers,
        "num_links": topo.num_links,
        "num_flex_algos": num_flex_algos,
        "excluded_pct": excluded_pct,
        "support_pct": support_pct,
        "mean_prefix_lfib": sr.mean_prefix_lfib,
        "min_prefix_lfib": sr.min_prefix_lfib,
        "max_prefix_lfib": sr.max_prefix_lfib,
        "mean_adj_lfib": sr.mean_adj_lfib,
        "mean_total_lfib": sr.mean_total_lfib,
        "min_total_lfib": sr.min_total_lfib,
        "max_total_lfib": sr.max_total_lfib,
        "mean_spf_runs": sr.mean_spf_runs,
        "min_spf_runs": sr.min_spf_runs,
        "max_spf_runs": sr.max_spf_runs,
    }
    return algo_rows, state_row


def _summarize_algo_df(df: pd.DataFrame, group_cols: list[str]) -> pd.DataFrame:
    """Aggregate raw per-run rows into mean, std, and 95% Student-t CI columns."""
    metrics_to_summarize = [
        "reachability_participants_pct",
        "reachability_network_pct",
        "num_components",
        "mean_delay_ms",
        "mean_algo0_delay_ms",
        "mean_delay_reduction_pct",
        "mean_delay_reduction_ms",
        "mean_cost_penalty_pct",
        "mean_prefix_lfib",
        "mean_total_lfib",
        "mean_spf_runs",
    ]
    summary_rows: list[dict[str, object]] = []
    for keys, grp in df.groupby(group_cols, sort=True):
        if not isinstance(keys, tuple):
            keys = (keys,)
        row: dict[str, object] = dict(zip(group_cols, keys, strict=True))
        row["n_seeds"] = int(len(grp))
        row["valid_delay_seeds"] = int((grp["comparable_pairs"] > 0).sum())

        for col in metrics_to_summarize:
            if col in {
                "mean_delay_ms",
                "mean_algo0_delay_ms",
                "mean_delay_reduction_pct",
                "mean_delay_reduction_ms",
                "mean_cost_penalty_pct",
            }:
                valid_grp = grp[grp["comparable_pairs"] > 0]
                vals = (
                    valid_grp[col].tolist()
                    if len(valid_grp) > 0
                    else [0.0]
                )
            else:
                vals = grp[col].tolist()
            st = summarize_samples(vals)
            row[f"{col}_mean"] = st.mean
            row[f"{col}_std"] = st.std
            row[f"{col}_ci95"] = st.ci95_half
        summary_rows.append(row)
    return pd.DataFrame(summary_rows)


def _summarize_state_df(df: pd.DataFrame) -> pd.DataFrame:
    """Summarize LFIB and SPF router state vs ``num_flex_algos`` (Table T5)."""
    rows: list[dict[str, object]] = []
    sorted_groups = list(df.groupby(["num_routers", "num_flex_algos", "excluded_pct", "support_pct"], sort=True))
    prev_prefix_mean: float | None = None
    prev_algos: int | None = None

    for (n_r, n_a, excl, supp), grp in sorted_groups:
        st_pref = summarize_samples(grp["mean_prefix_lfib"].tolist())
        st_adj = summarize_samples(grp["mean_adj_lfib"].tolist())
        st_tot = summarize_samples(grp["mean_total_lfib"].tolist())
        st_spf = summarize_samples(grp["mean_spf_runs"].tolist())

        if prev_prefix_mean is None or prev_algos is None or n_a == prev_algos:
            marginal_per_algo = 0.0
        else:
            marginal_per_algo = (st_pref.mean - prev_prefix_mean) / (n_a - prev_algos)

        rows.append(
            {
                "num_routers": int(n_r),
                "num_flex_algos": int(n_a),
                "total_algos": int(n_a) + 1,
                "excluded_pct": float(excl),
                "support_pct": float(supp),
                "n_seeds": int(len(grp)),
                "prefix_lfib_mean": st_pref.mean,
                "prefix_lfib_std": st_pref.std,
                "prefix_lfib_ci95": st_pref.ci95_half,
                "prefix_lfib_min": int(grp["min_prefix_lfib"].min()),
                "prefix_lfib_max": int(grp["max_prefix_lfib"].max()),
                "adj_lfib_mean": st_adj.mean,
                "total_lfib_mean": st_tot.mean,
                "total_lfib_std": st_tot.std,
                "total_lfib_ci95": st_tot.ci95_half,
                "total_lfib_min": int(grp["min_total_lfib"].min()),
                "total_lfib_max": int(grp["max_total_lfib"].max()),
                "spf_runs_mean": st_spf.mean,
                "spf_runs_std": st_spf.std,
                "spf_runs_ci95": st_spf.ci95_half,
                "spf_runs_min": int(grp["min_spf_runs"].min()),
                "spf_runs_max": int(grp["max_spf_runs"].max()),
                "marginal_prefix_lfib_per_added_algo": marginal_per_algo,
            }
        )
        prev_prefix_mean = st_pref.mean
        prev_algos = int(n_a)
    return pd.DataFrame(rows)


def _assert_finite_dataframe(df: pd.DataFrame, name: str) -> None:
    """Assert no NaN or infinite values exist in numeric columns of ``df``."""
    num_df = df.select_dtypes(include=[np.number])
    if num_df.isna().any().any():
        bad_cols = [c for c in num_df.columns if num_df[c].isna().any()]
        raise ValueError(f"NaN detected in {name} columns: {bad_cols}")
    arr = num_df.to_numpy(dtype=float)
    if not np.all(np.isfinite(arr)):
        raise ValueError(f"Inf detected in {name}")


def run_all_experiments(
    results_dir: str | Path = "results",
    master_seed: int = MASTER_SEED,
    num_seeds: int = NUM_SEEDS,
) -> dict[str, Path]:
    """Execute all sweeps, validation checks, and bonus experiments, writing CSVs.

    Args:
        results_dir: Output directory for CSV artifacts.
        master_seed: Master PRNG seed.
        num_seeds: Number of random seeds per setting (>= 10).

    Returns:
        Dictionary mapping logical output names to written CSV ``Path`` objects.

    Complexity:
        O(|settings| * num_seeds * |algos| * N^2).
    """
    out_dir = Path(results_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    seeds = generate_seed_list(master_seed=master_seed, count=num_seeds)
    written: dict[str, Path] = {}

    # 1. Sweep 1: Number of Flex-Algos (0, 1, 2, 4)
    sweep1_algo_rows: list[dict[str, object]] = []
    sweep1_state_rows: list[dict[str, object]] = []
    for k in SWEEP_NUM_ALGOS_VALUES:
        for seed in seeds:
            a_rows, s_row = _eval_setting_to_rows(
                sweep_name="num_algos",
                seed=seed,
                num_routers=BASELINE_N,
                num_flex_algos=k,
                excluded_pct=BASELINE_EXCLUDED_PCT,
                support_pct=BASELINE_SUPPORT_PCT,
            )
            sweep1_algo_rows.extend(a_rows)
            sweep1_state_rows.append(s_row)

    df_s1 = pd.DataFrame(sweep1_algo_rows)
    df_s1_state = pd.DataFrame(sweep1_state_rows)
    sum_s1 = _summarize_algo_df(
        df_s1,
        ["num_routers", "num_flex_algos", "excluded_pct", "support_pct", "algo_id", "metric_type"],
    )
    sum_state = _summarize_state_df(df_s1_state)

    # 2. Sweep 2: Constraint Strictness (0%, 5%, 10%, 15%, 20%, 30%)
    sweep2_rows: list[dict[str, object]] = []
    for excl in SWEEP_STRICTNESS_VALUES:
        for seed in seeds:
            a_rows, _ = _eval_setting_to_rows(
                sweep_name="strictness",
                seed=seed,
                num_routers=BASELINE_N,
                num_flex_algos=BASELINE_NUM_ALGOS,
                excluded_pct=excl,
                support_pct=BASELINE_SUPPORT_PCT,
            )
            sweep2_rows.extend(a_rows)
    df_s2 = pd.DataFrame(sweep2_rows)
    sum_s2 = _summarize_algo_df(
        df_s2,
        ["num_routers", "num_flex_algos", "excluded_pct", "support_pct", "algo_id", "metric_type"],
    )

    # 3. Sweep 3: Partial Deployment (40%, 50%, 60%, 75%, 85%, 100%)
    sweep3_rows: list[dict[str, object]] = []
    for supp in SWEEP_SUPPORT_VALUES:
        for seed in seeds:
            a_rows, _ = _eval_setting_to_rows(
                sweep_name="support",
                seed=seed,
                num_routers=BASELINE_N,
                num_flex_algos=BASELINE_NUM_ALGOS,
                excluded_pct=BASELINE_EXCLUDED_PCT,
                support_pct=supp,
            )
            sweep3_rows.extend(a_rows)
    df_s3 = pd.DataFrame(sweep3_rows)
    sum_s3 = _summarize_algo_df(
        df_s3,
        ["num_routers", "num_flex_algos", "excluded_pct", "support_pct", "algo_id", "metric_type"],
    )

    # 4. Heatmap grid: support_pct x excluded_pct (Figure F8)
    heat_rows: list[dict[str, object]] = []
    for supp in HEATMAP_SUPPORT_VALUES:
        for excl in HEATMAP_EXCLUDED_VALUES:
            for seed in seeds:
                a_rows, _ = _eval_setting_to_rows(
                    sweep_name="heatmap",
                    seed=seed,
                    num_routers=BASELINE_N,
                    num_flex_algos=BASELINE_NUM_ALGOS,
                    excluded_pct=excl,
                    support_pct=supp,
                )
                heat_rows.extend(a_rows)
    df_heat = pd.DataFrame(heat_rows)
    sum_heat = _summarize_algo_df(
        df_heat,
        ["num_routers", "num_flex_algos", "excluded_pct", "support_pct", "algo_id", "metric_type"],
    )

    # 5. Baseline pair-level delay reduction distribution (Figure F7)
    pair_dist_rows: list[dict[str, object]] = []
    fads_base = get_active_fads(BASELINE_NUM_ALGOS)
    for seed in seeds:
        topo = generate_waxman_topology(
            num_routers=BASELINE_N,
            excluded_pct=BASELINE_EXCLUDED_PCT,
            support_pct=BASELINE_SUPPORT_PCT,
            seed=seed,
        )
        res = evaluate_topology(topo, fads_base)
        for algo_id in (128, 129):
            for idx, val in enumerate(res.algo_metrics[algo_id].pair_delay_reductions_pct):
                pair_dist_rows.append(
                    {
                        "seed": seed,
                        "algo_id": algo_id,
                        "pair_idx": idx,
                        "delay_reduction_pct": float(val),
                    }
                )
    df_pair_dist = pd.DataFrame(pair_dist_rows)

    # 6. Hand-checkable 6-node baseline validation CSV
    val_topo = build_validation_6node_topology()
    val_res = evaluate_topology(val_topo, get_active_fads(2))
    val_rows: list[dict[str, object]] = []
    for algo_id in (0, 128, 129):
        spf_r = val_res.spf_results[algo_id]
        am = val_res.algo_metrics[algo_id]
        p03 = spf_r.paths[0][3]
        val_rows.append(
            {
                "algo_id": algo_id,
                "metric_type": am.metric_type,
                "num_participants": am.num_participants,
                "reachable_pairs": am.reachable_pairs,
                "reachability_participants_pct": am.reachability_participants_pct,
                "reachability_network_pct": am.reachability_network_pct,
                "path_0_to_3": "->".join(str(x) for x in p03),
                "path_0_to_3_cost": spf_r.path_costs[0][3],
                "path_0_to_3_delay_ms": spf_r.path_delays[0][3],
                "router0_sid": val_res.sid_table.get_prefix_sid(0, algo_id),
                "router0_prefix_lfib": val_res.state_report.per_router[0].per_algo_prefix_entries[algo_id],
                "router5_prefix_lfib": val_res.state_report.per_router[5].per_algo_prefix_entries[algo_id],
                "router0_total_spf_runs": val_res.state_report.per_router[0].spf_runs,
                "router5_total_spf_runs": val_res.state_report.per_router[5].spf_runs,
            }
        )
    df_val = pd.DataFrame(val_rows)

    # 7. Bonus B1: Algo-0 Segment List Length & SIDs Saved across strictness {5%, 15%, 30%}
    seg_rows: list[dict[str, object]] = []
    for excl in (0.05, 0.15, 0.30):
        for seed in seeds:
            topo = generate_waxman_topology(
                num_routers=BASELINE_N,
                excluded_pct=excl,
                support_pct=BASELINE_SUPPORT_PCT,
                seed=seed,
            )
            res = evaluate_topology(topo, fads_base)
            for algo_id in (128, 129):
                seg_sum = evaluate_segment_savings(
                    topo,
                    res.spf_results[DEFAULT_ALGO_ID],
                    res.spf_results[algo_id],
                    res.sid_table,
                )
                row = asdict(seg_sum)
                row["seed"] = seed
                row["num_routers"] = BASELINE_N
                row["excluded_pct"] = excl
                row["support_pct"] = BASELINE_SUPPORT_PCT
                seg_rows.append(row)
    df_seg = pd.DataFrame(seg_rows)
    sum_seg_rows: list[dict[str, object]] = []
    for (excl, algo_id), grp in df_seg.groupby(["excluded_pct", "algo_id"], sort=True):
        valid = grp[grp["num_paths"] > 0]
        st_len = summarize_samples(valid["mean_algo0_sids"].tolist())
        st_saved = summarize_samples(valid["mean_sids_saved"].tolist())
        st_multi = summarize_samples(valid["pct_paths_needing_multi_sid"].tolist())
        st_adj = summarize_samples(valid["mean_adj_sids"].tolist())
        sum_seg_rows.append(
            {
                "excluded_pct": float(excl),
                "algo_id": int(algo_id),
                "n_seeds": int(len(grp)),
                "mean_algo0_sids_mean": st_len.mean,
                "mean_algo0_sids_std": st_len.std,
                "mean_algo0_sids_ci95": st_len.ci95_half,
                "max_algo0_sids_observed": int(valid["max_algo0_sids"].max()),
                "mean_sids_saved_mean": st_saved.mean,
                "mean_sids_saved_std": st_saved.std,
                "mean_sids_saved_ci95": st_saved.ci95_half,
                "pct_multi_sid_mean": st_multi.mean,
                "pct_multi_sid_ci95": st_multi.ci95_half,
                "mean_adj_sids_mean": st_adj.mean,
            }
        )
    sum_seg = pd.DataFrame(sum_seg_rows)

    # 8. Bonus B2: Single-Link Failure Analysis across support {50%, 75%, 100%}
    fail_rows: list[dict[str, object]] = []
    for supp in (0.50, 0.75, 1.00):
        for seed in seeds:
            topo = generate_waxman_topology(
                num_routers=BASELINE_N,
                excluded_pct=BASELINE_EXCLUDED_PCT,
                support_pct=supp,
                seed=seed,
            )
            f_map = evaluate_single_link_failures(topo, fads_base)
            for f_sum in f_map.values():
                row = asdict(f_sum)
                row["seed"] = seed
                row["num_routers"] = BASELINE_N
                row["excluded_pct"] = BASELINE_EXCLUDED_PCT
                row["support_pct"] = supp
                fail_rows.append(row)
    df_fail = pd.DataFrame(fail_rows)
    sum_fail_rows: list[dict[str, object]] = []
    for (supp, algo_id), grp in df_fail.groupby(["support_pct", "algo_id"], sort=True):
        st_base = summarize_samples(grp["baseline_reach_participants_pct"].tolist())
        st_post = summarize_samples(grp["mean_post_reach_participants_pct"].tolist())
        st_loss_p = summarize_samples(grp["mean_loss_participants_pct"].tolist())
        st_max_p = summarize_samples(grp["max_loss_participants_pct"].tolist())
        st_loss_n = summarize_samples(grp["mean_loss_network_pct"].tolist())
        sum_fail_rows.append(
            {
                "support_pct": float(supp),
                "algo_id": int(algo_id),
                "n_seeds": int(len(grp)),
                "baseline_reach_part_mean": st_base.mean,
                "mean_post_reach_part_mean": st_post.mean,
                "mean_loss_part_mean": st_loss_p.mean,
                "mean_loss_part_std": st_loss_p.std,
                "mean_loss_part_ci95": st_loss_p.ci95_half,
                "worst_loss_part_mean": st_max_p.mean,
                "worst_loss_part_ci95": st_max_p.ci95_half,
                "mean_loss_net_mean": st_loss_n.mean,
                "mean_loss_net_ci95": st_loss_n.ci95_half,
            }
        )
    sum_fail = pd.DataFrame(sum_fail_rows)

    # 9. Bonus B3: Offline Embedded GML Sample Evaluation
    zoo_rows: list[dict[str, object]] = []
    for seed in seeds[:10]:
        z_topo = parse_gml_to_topology(
            EMBEDDED_SAMPLE_GML,
            excluded_pct=BASELINE_EXCLUDED_PCT,
            support_pct=BASELINE_SUPPORT_PCT,
            seed=seed,
            cost_mode="random",
            source_name="embedded_sample_gml",
        )
        z_res = evaluate_topology(z_topo, fads_base)
        for algo_id in (0, 128, 129):
            am = z_res.algo_metrics[algo_id]
            zoo_rows.append(
                {
                    "source": "embedded_sample_gml",
                    "seed": seed,
                    "num_routers": z_topo.num_routers,
                    "num_links": z_topo.num_links,
                    "algo_id": algo_id,
                    "reachability_participants_pct": am.reachability_participants_pct,
                    "mean_delay_reduction_pct": am.mean_delay_reduction_pct,
                    "mean_cost_penalty_pct": am.mean_cost_penalty_pct,
                }
            )
    df_zoo = pd.DataFrame(zoo_rows)

    # 10. Table T1 (baseline parameter summary) & Table T2 (FAD definitions)
    base_df = df_s1[(df_s1["num_flex_algos"] == BASELINE_NUM_ALGOS) & (df_s1["algo_id"] == 0)]
    t1_rows = [
        {"parameter": "Number of routers (N)", "value": str(BASELINE_N), "notes": "Waxman geometric placement on [0,1]^2"},
        {"parameter": "Links per topology |E|", "value": f"{base_df['num_links'].mean():.1f}", "notes": f"Mean degree {base_df['avg_degree'].mean():.2f}"},
        {"parameter": "IGP link cost range", "value": "1 to 50", "notes": "Uniform integer per link"},
        {"parameter": "Link delay range", "value": "~1 to 25 ms", "notes": "Euclidean distance x jitter [0.65, 1.55]"},
        {"parameter": "Baseline Flex-Algos", "value": f"{BASELINE_NUM_ALGOS} (+ Algo 0)", "notes": "Algo 128 (delay), Algo 129 (IGP)"},
        {"parameter": "Baseline excluded links", "value": f"{int(BASELINE_EXCLUDED_PCT * 100)}%", "notes": "Disjoint red and blue sets"},
        {"parameter": "Baseline router support", "value": f"{int(BASELINE_SUPPORT_PCT * 100)}%", "notes": "All routers support Algo 0"},
        {"parameter": "Seeds per setting", "value": str(num_seeds), "notes": f"Master seed {master_seed}, t-95% CI"},
    ]
    df_t1 = pd.DataFrame(t1_rows)

    df_t2 = pd.DataFrame(
        [
            {
                "algo_id": fad.algo_id,
                "name": fad.name,
                "metric_type": fad.metric_type,
                "exclude_colors": ",".join(sorted(fad.exclude_colors)) if fad.exclude_colors else "none",
                "srgb_start": 16000 + idx * BASELINE_N,
                "description": fad.description,
            }
            for idx, fad in enumerate(get_active_fads(4))
        ]
    )

    outputs: dict[str, pd.DataFrame] = {
        "raw_sweep_num_algos": df_s1,
        "raw_sweep_num_algos_state": df_s1_state,
        "raw_sweep_strictness": df_s2,
        "raw_sweep_support": df_s3,
        "raw_heatmap": df_heat,
        "baseline_pair_distribution": df_pair_dist,
        "baseline_6node_validation": df_val,
        "summary_sweep_num_algos": sum_s1,
        "summary_sweep_strictness": sum_s2,
        "summary_sweep_support": sum_s3,
        "summary_router_state": sum_state,
        "summary_heatmap": sum_heat,
        "raw_bonus_segments": df_seg,
        "summary_bonus_segments": sum_seg,
        "raw_bonus_failures": df_fail,
        "summary_bonus_failures": sum_fail,
        "raw_bonus_zoo_sample": df_zoo,
        "table_t1_baseline": df_t1,
        "table_t2_fads": df_t2,
    }

    for name, df in outputs.items():
        _assert_finite_dataframe(df, name)
        path = out_dir / f"{name}.csv"
        df.to_csv(path, index=False, float_format="%.6f")
        written[name] = path

    return written
