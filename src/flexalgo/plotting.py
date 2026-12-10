"""Publication-quality Matplotlib figure generation (PNG 300 dpi + vector PDF).

Uses colour-blind-safe Okabe-Ito palette and pure Matplotlib (no NetworkX).
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from flexalgo.fad import get_active_fads
from flexalgo.metrics import evaluate_topology
from flexalgo.topology import generate_waxman_topology

# Okabe-Ito colour-blind-safe palette
PALETTE = {
    "blue": "#0072B2",
    "vermillion": "#D55E00",
    "bluish_green": "#009E73",
    "orange": "#E69F00",
    "sky_blue": "#56B4E9",
    "purple": "#CC79A7",
    "grey": "#666666",
    "black": "#111111",
}

ALGO_LABELS = {
    0: "Algo 0 (Default IGP)",
    128: "Algo 128 (Delay, Excl. Red)",
    129: "Algo 129 (IGP, Excl. Red)",
    130: "Algo 130 (Delay, Excl. Blue)",
    131: "Algo 131 (IGP, Excl. Blue)",
}

ALGO_COLOURS = {
    0: PALETTE["black"],
    128: PALETTE["blue"],
    129: PALETTE["vermillion"],
    130: PALETTE["bluish_green"],
    131: PALETTE["purple"],
}

ALGO_MARKERS = {
    0: "s",
    128: "o",
    129: "^",
    130: "D",
    131: "v",
}


def _configure_style() -> None:
    """Apply clean publication typography and layout defaults."""
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 9,
            "axes.titlesize": 10,
            "axes.labelsize": 9,
            "xtick.labelsize": 8.5,
            "ytick.labelsize": 8.5,
            "legend.fontsize": 8,
            "figure.titlesize": 11,
            "axes.grid": True,
            "grid.alpha": 0.25,
            "grid.linestyle": "--",
            "axes.spines.top": False,
            "axes.spines.right": False,
        }
    )


def _save_fig(fig: plt.Figure, out_dir: Path, stem: str) -> list[Path]:
    """Save ``fig`` as both 300-DPI PNG and vector PDF."""
    png_path = out_dir / f"{stem}.png"
    pdf_path = out_dir / f"{stem}.pdf"
    fig.savefig(png_path, dpi=300, bbox_inches="tight")
    fig.savefig(pdf_path, bbox_inches="tight")
    plt.close(fig)
    return [png_path, pdf_path]


def plot_example_topology(out_dir: Path, seed: int = 7) -> list[Path]:
    """F1: Draw an example 20-router SR-MPLS topology with link colours, support, and paths."""
    topo = generate_waxman_topology(
        num_routers=20, excluded_pct=0.15, support_pct=0.75, seed=seed
    )
    res = evaluate_topology(topo, get_active_fads(2))
    spf0 = res.spf_results[0]
    spf128 = res.spf_results[128]

    # Pick a pair among Algo 128 participants where Algo 0 and Algo 128 take distinct paths.
    chosen_pair: tuple[int, int] | None = None
    best_gain = -1.0
    for u in spf128.active_nodes:
        for v, p128 in spf128.paths.get(u, {}).items():
            p0 = spf0.paths[u][v]
            if p128 != p0:
                gain = spf0.path_delays[u][v] - spf128.path_delays[u][v]
                if gain > best_gain:
                    best_gain = gain
                    chosen_pair = (u, v)

    fig, ax = plt.subplots(figsize=(6.8, 4.6))

    # Draw base links by administrative colour
    for link in topo.links:
        x1, y1 = topo.positions[link.u]
        x2, y2 = topo.positions[link.v]
        if link.colour == "red":
            c, ls, lw, alpha = PALETTE["vermillion"], "--", 1.3, 0.75
        elif link.colour == "blue":
            c, ls, lw, alpha = PALETTE["sky_blue"], ":", 1.3, 0.75
        else:
            c, ls, lw, alpha = "#BBBBBB", "-", 1.0, 0.65
        ax.plot([x1, x2], [y1, y2], color=c, linestyle=ls, linewidth=lw, alpha=alpha, zorder=1)

    # Highlight chosen Algo 0 vs Algo 128 paths if found
    if chosen_pair is not None:
        u, v = chosen_pair
        p0 = spf0.paths[u][v]
        p128 = spf128.paths[u][v]
        for idx in range(len(p0) - 1):
            x1, y1 = topo.positions[p0[idx]]
            x2, y2 = topo.positions[p0[idx + 1]]
            ax.plot([x1, x2], [y1, y2], color=PALETTE["orange"], linewidth=3.0, alpha=0.8, zorder=2)
        for idx in range(len(p128) - 1):
            x1, y1 = topo.positions[p128[idx]]
            x2, y2 = topo.positions[p128[idx + 1]]
            ax.plot([x1, x2], [y1, y2], color=PALETTE["bluish_green"], linewidth=2.2, alpha=0.95, zorder=3)

    # Draw routers (participating vs unsupported for Algo 128)
    sup_nodes = [r for r in topo.routers if topo.supports(r, 128)]
    unsup_nodes = [r for r in topo.routers if not topo.supports(r, 128)]

    ax.scatter(
        [topo.positions[r][0] for r in sup_nodes],
        [topo.positions[r][1] for r in sup_nodes],
        s=150,
        facecolor=PALETTE["blue"],
        edgecolor="white",
        linewidth=1.1,
        zorder=4,
        label="Algo 128 Supported Router",
    )
    if unsup_nodes:
        ax.scatter(
            [topo.positions[r][0] for r in unsup_nodes],
            [topo.positions[r][1] for r in unsup_nodes],
            s=150,
            marker="X",
            facecolor="#888888",
            edgecolor="black",
            linewidth=0.8,
            zorder=4,
            label="Unsupported Router (Algo 128)",
        )

    for r in topo.routers:
        x, y = topo.positions[r]
        ax.text(
            x,
            y,
            str(r),
            ha="center",
            va="center",
            fontsize=7.2,
            fontweight="bold",
            color="white" if topo.supports(r, 128) else "black",
            zorder=5,
        )

    # Legend proxies for links and highlighted paths
    ax.plot([], [], color="#BBBBBB", lw=1.2, label="Uncoloured link")
    ax.plot([], [], color=PALETTE["vermillion"], ls="--", lw=1.4, label="Red link (excluded by 128/129)")
    ax.plot([], [], color=PALETTE["sky_blue"], ls=":", lw=1.4, label="Blue link")
    if chosen_pair is not None:
        u, v = chosen_pair
        d0 = spf0.path_delays[u][v]
        d128 = spf128.path_delays[u][v]
        ax.plot([], [], color=PALETTE["orange"], lw=3.0, label=f"Algo 0 ({u}->{v}): {d0:.1f} ms")
        ax.plot([], [], color=PALETTE["bluish_green"], lw=2.2, label=f"Algo 128 ({u}->{v}): {d128:.1f} ms")

    ax.set_title("Example SR-MPLS Topology (N=20, 15% Excluded Links, 75% Algo-128 Support)")
    ax.set_xlabel("Normalized X Coordinate (unit square)")
    ax.set_ylabel("Normalized Y Coordinate (unit square)")
    ax.set_xlim(-0.04, 1.04)
    ax.set_ylim(-0.04, 1.04)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=3, frameon=True)
    return _save_fig(fig, out_dir, "fig1_example_topology")


def plot_delay_reduction_sweeps(
    sum_s1: pd.DataFrame, sum_s2: pd.DataFrame, sum_s3: pd.DataFrame, out_dir: Path
) -> list[Path]:
    """F2: Delay reduction (%) vs strictness, #algos, and partial deployment (mean +- 95% CI)."""
    fig, axes = plt.subplots(1, 3, figsize=(11.5, 3.6), sharey=True)

    # Panel (a): vs Exclusion Strictness (%)
    ax = axes[0]
    for aid in (128, 129):
        sub = sum_s2[sum_s2["algo_id"] == aid].sort_values("excluded_pct")
        ax.errorbar(
            sub["excluded_pct"] * 100.0,
            sub["mean_delay_reduction_pct_mean"],
            yerr=sub["mean_delay_reduction_pct_ci95"],
            marker=ALGO_MARKERS[aid],
            color=ALGO_COLOURS[aid],
            capsize=3,
            linewidth=1.7,
            label=ALGO_LABELS[aid],
        )
    ax.axhline(0.0, color="#444444", linewidth=0.9, linestyle="--")
    ax.set_title("(a) vs. Exclusion Strictness")
    ax.set_xlabel("Excluded Links per Colour (%)")
    ax.set_ylabel("Delay Reduction vs. Algo 0 (%)")

    # Panel (b): vs Number of Flex-Algos
    ax = axes[1]
    for aid in (128, 129, 130, 131):
        sub = sum_s1[(sum_s1["algo_id"] == aid) & (sum_s1["num_flex_algos"] >= 1)].sort_values("num_flex_algos")
        if sub.empty:
            continue
        ax.errorbar(
            sub["num_flex_algos"],
            sub["mean_delay_reduction_pct_mean"],
            yerr=sub["mean_delay_reduction_pct_ci95"],
            marker=ALGO_MARKERS[aid],
            color=ALGO_COLOURS[aid],
            capsize=3,
            linewidth=1.7,
            label=ALGO_LABELS[aid],
        )
    ax.axhline(0.0, color="#444444", linewidth=0.9, linestyle="--")
    ax.set_title("(b) vs. Number of Flex-Algos")
    ax.set_xlabel("Deployed Flex-Algos (#)")
    ax.set_xticks([1, 2, 4])

    # Panel (c): vs Partial Deployment Support (%)
    ax = axes[2]
    for aid in (128, 129):
        sub = sum_s3[sum_s3["algo_id"] == aid].sort_values("support_pct")
        ax.errorbar(
            sub["support_pct"] * 100.0,
            sub["mean_delay_reduction_pct_mean"],
            yerr=sub["mean_delay_reduction_pct_ci95"],
            marker=ALGO_MARKERS[aid],
            color=ALGO_COLOURS[aid],
            capsize=3,
            linewidth=1.7,
            label=ALGO_LABELS[aid],
        )
    ax.axhline(0.0, color="#444444", linewidth=0.9, linestyle="--")
    ax.set_title("(c) vs. Partial Deployment")
    ax.set_xlabel("Router Support (%)")

    handles, labels = axes[1].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, -0.02), ncol=2, frameon=True)
    fig.suptitle("Delay Reduction Relative to Default Algo 0 (Mean ± 95% Student-t CI, n=15 seeds)")
    fig.tight_layout(rect=[0, 0.08, 1, 0.94])
    return _save_fig(fig, out_dir, "fig2_delay_reduction")


def plot_reachability_vs_support(sum_s3: pd.DataFrame, out_dir: Path) -> list[Path]:
    """F3: Reachability vs partial deployment showing both participant and network-wide denominators."""
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 3.8), sharey=True)

    for ax, col, title in [
        (axes[0], "reachability_participants_pct", "(a) Among Participating Routers [P(P-1)]"),
        (axes[1], "reachability_network_pct", "(b) Network-Wide Pairs [N(N-1)]"),
    ]:
        for aid in (0, 128, 129):
            sub = sum_s3[sum_s3["algo_id"] == aid].sort_values("support_pct")
            ax.errorbar(
                sub["support_pct"] * 100.0,
                sub[f"{col}_mean"],
                yerr=sub[f"{col}_ci95"],
                marker=ALGO_MARKERS[aid],
                color=ALGO_COLOURS[aid],
                capsize=3,
                linewidth=1.7,
                label=ALGO_LABELS[aid],
            )
        ax.set_title(title)
        ax.set_xlabel("Router Support (%)")
        ax.set_ylim(-3, 106)
    axes[0].set_ylabel("Reachable Router Pairs (%)")

    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, -0.02), ncol=3, frameon=True)
    fig.suptitle("Reachability vs. Partial Deployment (15% Excluded Links, Mean ± 95% CI, n=15)")
    fig.tight_layout(rect=[0, 0.08, 1, 0.93])
    return _save_fig(fig, out_dir, "fig3_reachability_vs_support")


def plot_reachability_vs_strictness(sum_s2: pd.DataFrame, out_dir: Path) -> list[Path]:
    """F4: Reachability and connected components vs link exclusion strictness (100% support)."""
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 3.8))

    ax = axes[0]
    for aid in (0, 128, 129):
        sub = sum_s2[sum_s2["algo_id"] == aid].sort_values("excluded_pct")
        ax.errorbar(
            sub["excluded_pct"] * 100.0,
            sub["reachability_participants_pct_mean"],
            yerr=sub["reachability_participants_pct_ci95"],
            marker=ALGO_MARKERS[aid],
            color=ALGO_COLOURS[aid],
            capsize=3,
            linewidth=1.7,
            label=ALGO_LABELS[aid],
        )
    ax.set_title("(a) Reachability vs. Exclusion Strictness")
    ax.set_xlabel("Excluded Links per Colour (%)")
    ax.set_ylabel("Reachable Pairs (%)")
    ax.set_ylim(30, 105)

    ax2 = axes[1]
    for aid in (0, 128, 129):
        sub = sum_s2[sum_s2["algo_id"] == aid].sort_values("excluded_pct")
        ax2.errorbar(
            sub["excluded_pct"] * 100.0,
            sub["num_components_mean"],
            yerr=sub["num_components_ci95"],
            marker=ALGO_MARKERS[aid],
            color=ALGO_COLOURS[aid],
            capsize=3,
            linewidth=1.7,
            label=ALGO_LABELS[aid],
        )
    ax2.set_title("(b) Connected Components vs. Exclusion Strictness")
    ax2.set_xlabel("Excluded Links per Colour (%)")
    ax2.set_ylabel("Connected Components (count)")

    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, -0.02), ncol=3, frameon=True)
    fig.suptitle("Topology Fragmentation Under Colour Exclusion (100% Support, Mean ± 95% CI, n=15)")
    fig.tight_layout(rect=[0, 0.08, 1, 0.93])
    return _save_fig(fig, out_dir, "fig4_reachability_vs_strictness")


def plot_lfib_vs_algos(sum_state: pd.DataFrame, out_dir: Path) -> list[Path]:
    """F5: Per-router LFIB entries (Prefix-SID primary & Total incl. Adj-SID) vs #Flex-Algos."""
    sub = sum_state.sort_values("num_flex_algos")
    fig, ax = plt.subplots(figsize=(6.4, 4.0))

    ax.errorbar(
        sub["num_flex_algos"],
        sub["prefix_lfib_mean"],
        yerr=sub["prefix_lfib_ci95"],
        marker="o",
        color=PALETTE["blue"],
        capsize=4,
        linewidth=2.0,
        label="Prefix-SID LFIB Entries (Primary)",
    )
    ax.errorbar(
        sub["num_flex_algos"],
        sub["total_lfib_mean"],
        yerr=sub["total_lfib_ci95"],
        marker="s",
        linestyle="--",
        color=PALETTE["vermillion"],
        capsize=4,
        linewidth=1.8,
        label="Total LFIB Entries (Prefix-SID + Adj-SID)",
    )

    for _, row in sub.iterrows():
        ax.annotate(
            f"{row['prefix_lfib_mean']:.1f}",
            (row["num_flex_algos"], row["prefix_lfib_mean"]),
            textcoords="offset points",
            xytext=(0, -14),
            ha="center",
            fontsize=8,
            color=PALETTE["blue"],
        )

    ax.set_title("Per-Router LFIB Size vs. Number of Flex-Algos (Mean ± 95% CI, n=15)")
    ax.set_xlabel("Number of Deployed Flex-Algos (Algo 0 always included)")
    ax.set_ylabel("LFIB Entries per Router (count)")
    ax.set_xticks(sub["num_flex_algos"].tolist())
    ax.set_ylim(0, sub["total_lfib_mean"].max() * 1.18)
    ax.legend(loc="upper left", frameon=True)
    fig.tight_layout()
    return _save_fig(fig, out_dir, "fig5_lfib_vs_algos")


def plot_spf_vs_algos(sum_state: pd.DataFrame, out_dir: Path) -> list[Path]:
    """F6: Per-router SPF computations vs number of Flex-Algos."""
    sub = sum_state.sort_values("num_flex_algos")
    fig, ax = plt.subplots(figsize=(6.2, 3.8))

    ax.errorbar(
        sub["num_flex_algos"],
        sub["spf_runs_mean"],
        yerr=sub["spf_runs_ci95"],
        marker="D",
        color=PALETTE["bluish_green"],
        capsize=4,
        linewidth=2.0,
        label="Measured SPF Runs per Router (1 + #Flex-Algos)",
    )
    for _, row in sub.iterrows():
        ax.annotate(
            f"{int(round(row['spf_runs_mean']))}",
            (row["num_flex_algos"], row["spf_runs_mean"]),
            textcoords="offset points",
            xytext=(0, 8),
            ha="center",
            fontsize=8.5,
            fontweight="bold",
        )

    ax.set_title("Per-Router SPF Computations vs. Number of Flex-Algos (100% Support)")
    ax.set_xlabel("Number of Deployed Flex-Algos (Algo 0 always included)")
    ax.set_ylabel("SPF Computations per Router (count)")
    ax.set_xticks(sub["num_flex_algos"].tolist())
    ax.set_ylim(0, sub["spf_runs_mean"].max() + 1.2)
    ax.legend(loc="upper left", frameon=True)
    fig.tight_layout()
    return _save_fig(fig, out_dir, "fig6_spf_vs_algos")


def plot_delay_distribution(df_pair_dist: pd.DataFrame, out_dir: Path) -> list[Path]:
    """F7: Boxplot + Empirical CDF of pair-level delay reduction at baseline."""
    d128 = df_pair_dist[df_pair_dist["algo_id"] == 128]["delay_reduction_pct"].to_numpy()
    d129 = df_pair_dist[df_pair_dist["algo_id"] == 129]["delay_reduction_pct"].to_numpy()

    fig, axes = plt.subplots(1, 2, figsize=(9.4, 3.8))

    ax1 = axes[0]
    bp = ax1.boxplot(
        [d128, d129],
        tick_labels=["Algo 128\n(Min-Delay)", "Algo 129\n(Min-IGP)"],
        patch_artist=True,
        showfliers=False,
        medianprops={"color": "black", "linewidth": 1.6},
    )
    for patch, col in zip(bp["boxes"], [PALETTE["blue"], PALETTE["vermillion"]], strict=True):
        patch.set_facecolor(col)
        patch.set_alpha(0.65)
    ax1.axhline(0.0, color="#444444", linestyle="--", linewidth=0.9)
    ax1.set_title("(a) Per-Pair Delay Reduction Distribution")
    ax1.set_ylabel("Delay Reduction vs. Algo 0 (%)")

    ax2 = axes[1]
    for arr, label, col in [
        (d128, "Algo 128 (Delay, Excl. Red)", PALETTE["blue"]),
        (d129, "Algo 129 (IGP, Excl. Red)", PALETTE["vermillion"]),
    ]:
        sorted_x = np.sort(arr)
        cdf = np.arange(1, len(sorted_x) + 1) / len(sorted_x)
        ax2.plot(sorted_x, cdf, color=col, linewidth=1.8, label=label)
    ax2.axvline(0.0, color="#444444", linestyle="--", linewidth=0.9)
    ax2.set_xlim(-100.0, 100.0)
    ax2.set_title("(b) Empirical CDF of Pair Delay Reduction")
    ax2.set_xlabel("Delay Reduction vs. Algo 0 (%, clipped to [-100, 100])")
    ax2.set_ylabel("Cumulative Fraction of Pairs")
    ax2.legend(loc="upper left", frameon=True)

    fig.suptitle("Baseline Per-Pair Delay Reduction Distribution (N=20, 15% Excl., 100% Support, 15 Seeds)")
    fig.tight_layout(rect=[0, 0, 1, 0.93])
    return _save_fig(fig, out_dir, "fig7_delay_distribution")


def plot_reachability_heatmap(sum_heat: pd.DataFrame, out_dir: Path) -> list[Path]:
    """F8: Heatmap of Algo-128 reachability vs (support %, excluded %)."""
    sub = sum_heat[sum_heat["algo_id"] == 128].copy()
    sub["support_pct_int"] = (sub["support_pct"] * 100).round().astype(int)
    sub["excluded_pct_int"] = (sub["excluded_pct"] * 100).round().astype(int)

    piv_part = sub.pivot(
        index="support_pct_int", columns="excluded_pct_int", values="reachability_participants_pct_mean"
    ).sort_index(ascending=False)
    piv_net = sub.pivot(
        index="support_pct_int", columns="excluded_pct_int", values="reachability_network_pct_mean"
    ).sort_index(ascending=False)

    fig, axes = plt.subplots(1, 2, figsize=(10.2, 4.1), sharey=True)
    for idx_ax, (ax, piv, title) in enumerate([
        (axes[0], piv_part, "(a) Participant Reachability (%) [P(P-1)]"),
        (axes[1], piv_net, "(b) Network-Wide Reachability (%) [N(N-1)]"),
    ]):
        im = ax.imshow(piv.to_numpy(), cmap="viridis", vmin=0.0, vmax=100.0, aspect="auto")
        ax.grid(False)
        ax.set_xticks(range(len(piv.columns)))
        ax.set_xticklabels([f"{c}%" for c in piv.columns])
        ax.set_yticks(range(len(piv.index)))
        ax.set_yticklabels([f"{r}%" for r in piv.index])
        ax.set_xlabel("Excluded Links per Colour (%)")
        if idx_ax == 0:
            ax.set_ylabel("Router Support (%)")
        ax.set_title(title)

        vals = piv.to_numpy()
        for i in range(vals.shape[0]):
            for j in range(vals.shape[1]):
                v = vals[i, j]
                txt_col = "white" if v < 55.0 else "black"
                ax.text(j, i, f"{v:.1f}%", ha="center", va="center", color=txt_col, fontsize=8)

    fig.subplots_adjust(left=0.08, right=0.88, top=0.82, bottom=0.14, wspace=0.10)
    cbar_ax = fig.add_axes([0.90, 0.14, 0.02, 0.68])
    cbar = fig.colorbar(im, cax=cbar_ax)
    cbar.set_label("Reachable Pairs (%)")
    fig.suptitle("Algo 128 Reachability Across Partial Deployment & Exclusion Strictness (n=15)")
    return _save_fig(fig, out_dir, "fig8_reachability_heatmap")


def plot_bonus_results(
    sum_seg: pd.DataFrame, sum_fail: pd.DataFrame, out_dir: Path
) -> list[Path]:
    """F9: Bonus B1 (SIDs saved vs strictness) and B2 (link failure reachability loss vs support)."""
    fig, axes = plt.subplots(1, 2, figsize=(9.8, 3.9))

    # Panel (a): B1 Algo-0 Segment List Length / SIDs Saved
    ax1 = axes[0]
    for aid in (128, 129):
        sub = sum_seg[sum_seg["algo_id"] == aid].sort_values("excluded_pct")
        ax1.errorbar(
            sub["excluded_pct"] * 100.0,
            sub["mean_sids_saved_mean"],
            yerr=sub["mean_sids_saved_ci95"],
            marker=ALGO_MARKERS[aid],
            color=ALGO_COLOURS[aid],
            capsize=3,
            linewidth=1.8,
            label=ALGO_LABELS[aid],
        )
    ax1.set_title("(a) Bonus B1: SIDs Saved vs. Algo-0 Segment List")
    ax1.set_xlabel("Excluded Links per Colour (%)")
    ax1.set_ylabel("Mean SIDs Saved per Path (count)")
    ax1.legend(loc="upper left", frameon=True)

    # Panel (b): B2 Single-Link Failure Reachability Loss
    ax2 = axes[1]
    for aid in (0, 128, 129):
        sub = sum_fail[sum_fail["algo_id"] == aid].sort_values("support_pct")
        ax2.errorbar(
            sub["support_pct"] * 100.0,
            sub["mean_loss_part_mean"],
            yerr=sub["mean_loss_part_ci95"],
            marker=ALGO_MARKERS[aid],
            color=ALGO_COLOURS[aid],
            capsize=3,
            linewidth=1.8,
            label=ALGO_LABELS[aid],
        )
    ax2.set_title("(b) Bonus B2: Single-Link Failure Reachability Loss")
    ax2.set_xlabel("Router Support (%)")
    ax2.set_ylabel("Mean Participant Reachability Loss (pp)")
    ax2.legend(loc="upper right", frameon=True)

    fig.suptitle("Bonus Evaluations: Label-Stack Compression & Single-Link Resiliency (Mean ± 95% CI, n=15)")
    fig.tight_layout(rect=[0, 0, 1, 0.93])
    return _save_fig(fig, out_dir, "fig9_bonus_analysis")


def generate_all_figures(
    results_dir: str | Path = "results",
    figures_dir: str | Path = "figures",
) -> dict[str, list[Path]]:
    """Read summary CSVs from ``results_dir`` and generate figures F1-F9 in ``figures_dir``.

    Args:
        results_dir: Directory containing experiment summary CSV files.
        figures_dir: Destination directory for PNG (300 dpi) and PDF figures.

    Returns:
        Mapping ``figure_key -> [png_path, pdf_path]``.

    Complexity:
        O(1) relative to simulation (plots aggregated CSVs).
    """
    _configure_style()
    res_dir = Path(results_dir)
    fig_dir = Path(figures_dir)
    fig_dir.mkdir(parents=True, exist_ok=True)

    sum_s1 = pd.read_csv(res_dir / "summary_sweep_num_algos.csv")
    sum_s2 = pd.read_csv(res_dir / "summary_sweep_strictness.csv")
    sum_s3 = pd.read_csv(res_dir / "summary_sweep_support.csv")
    sum_state = pd.read_csv(res_dir / "summary_router_state.csv")
    sum_heat = pd.read_csv(res_dir / "summary_heatmap.csv")
    df_pair = pd.read_csv(res_dir / "baseline_pair_distribution.csv")
    sum_seg = pd.read_csv(res_dir / "summary_bonus_segments.csv")
    sum_fail = pd.read_csv(res_dir / "summary_bonus_failures.csv")

    return {
        "F1": plot_example_topology(fig_dir),
        "F2": plot_delay_reduction_sweeps(sum_s1, sum_s2, sum_s3, fig_dir),
        "F3": plot_reachability_vs_support(sum_s3, fig_dir),
        "F4": plot_reachability_vs_strictness(sum_s2, fig_dir),
        "F5": plot_lfib_vs_algos(sum_state, fig_dir),
        "F6": plot_spf_vs_algos(sum_state, fig_dir),
        "F7": plot_delay_distribution(df_pair, fig_dir),
        "F8": plot_reachability_heatmap(sum_heat, fig_dir),
        "F9": plot_bonus_results(sum_seg, sum_fail, fig_dir),
    }
