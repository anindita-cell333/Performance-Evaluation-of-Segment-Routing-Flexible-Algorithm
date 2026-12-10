"""Interactive CLI demonstration of SR-MPLS Flex-Algo pruning, SPF, SIDs, and LFIB state."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT_DIR = Path(__file__).resolve().parent
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from flexalgo.fad import DEFAULT_ALGO_ID, get_active_fads  # noqa: E402
from flexalgo.metrics import evaluate_topology  # noqa: E402
from flexalgo.pruning import connected_components_bfs  # noqa: E402
from flexalgo.segments import count_algo0_shortest_paths, encode_path_algo0  # noqa: E402
from flexalgo.topology import generate_waxman_topology  # noqa: E402


def _pick_demo_pair(res, preferred_src: int | None, preferred_dst: int | None) -> tuple[int, int]:
    """Select an informative (src, dst) pair where Algo 0 and Algo 128 differ if possible."""
    spf0 = res.spf_results[0]
    spf128 = res.spf_results.get(128)
    if preferred_src is not None and preferred_dst is not None:
        return preferred_src, preferred_dst

    if spf128 is not None:
        best_pair: tuple[int, int] | None = None
        best_gain = -1.0
        for u in spf128.active_nodes:
            for v, p128 in spf128.paths.get(u, {}).items():
                if v in spf0.paths.get(u, {}) and p128 != spf0.paths[u][v]:
                    gain = spf0.path_delays[u][v] - spf128.path_delays[u][v]
                    if gain > best_gain:
                        best_gain = gain
                        best_pair = (u, v)
        if best_pair is not None:
            return best_pair
        for u in spf128.active_nodes:
            for v in spf128.paths.get(u, {}):
                return (u, v)

    return (0, 1)


def _save_demo_figure(res, src: int, dst: int, out_path: Path) -> None:
    """Save topology diagram comparing Algo 0 and Algo 128 paths for (src, dst)."""
    topo = res.topology
    spf0 = res.spf_results[0]
    spf128 = res.spf_results.get(128)

    fig, ax = plt.subplots(figsize=(6.8, 4.6))
    for link in topo.links:
        x1, y1 = topo.positions[link.u]
        x2, y2 = topo.positions[link.v]
        if link.colour == "red":
            c, ls, lw = "#D55E00", "--", 1.3
        elif link.colour == "blue":
            c, ls, lw = "#56B4E9", ":", 1.3
        else:
            c, ls, lw = "#BBBBBB", "-", 1.0
        ax.plot([x1, x2], [y1, y2], color=c, linestyle=ls, linewidth=lw, alpha=0.75, zorder=1)

    if dst in spf0.paths.get(src, {}):
        p0 = spf0.paths[src][dst]
        for i in range(len(p0) - 1):
            x1, y1 = topo.positions[p0[i]]
            x2, y2 = topo.positions[p0[i + 1]]
            ax.plot([x1, x2], [y1, y2], color="#E69F00", linewidth=3.2, alpha=0.85, zorder=2)
        ax.plot(
            [],
            [],
            color="#E69F00",
            lw=3.2,
            label=f"Algo 0 ({src}->{dst}): delay={spf0.path_delays[src][dst]:.2f} ms",
        )

    if spf128 is not None and dst in spf128.paths.get(src, {}):
        p128 = spf128.paths[src][dst]
        for i in range(len(p128) - 1):
            x1, y1 = topo.positions[p128[i]]
            x2, y2 = topo.positions[p128[i + 1]]
            ax.plot([x1, x2], [y1, y2], color="#009E73", linewidth=2.2, alpha=0.95, zorder=3)
        ax.plot(
            [],
            [],
            color="#009E73",
            lw=2.2,
            label=f"Algo 128 ({src}->{dst}): delay={spf128.path_delays[src][dst]:.2f} ms",
        )

    for r in topo.routers:
        x, y = topo.positions[r]
        supported = spf128 is None or topo.supports(r, 128)
        ax.scatter(
            [x],
            [y],
            s=190,
            marker="o" if supported else "X",
            facecolor="#0072B2" if supported else "#888888",
            edgecolor="black" if not supported else "white",
            zorder=4,
        )
        ax.text(
            x,
            y,
            str(r),
            ha="center",
            va="center",
            fontsize=8,
            fontweight="bold",
            color="white" if supported else "black",
            zorder=5,
        )

    ax.plot([], [], color="#D55E00", ls="--", lw=1.3, label="Red link")
    ax.plot([], [], color="#56B4E9", ls=":", lw=1.3, label="Blue link")
    ax.set_title(f"Flex-Algo Demo (N={topo.num_routers}, seed={topo.seed}, path {src}->{dst})")
    ax.set_xlim(-0.05, 1.05)
    ax.set_ylim(-0.05, 1.05)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.08), ncol=2, frameon=True, fontsize=8)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def run_demo(
    seed: int = 42,
    num_algos: int = 2,
    excluded_pct: float = 0.15,
    support_pct: float = 0.75,
    num_routers: int = 12,
    src: int | None = None,
    dst: int | None = None,
    out_fig: Path = Path("figures/demo_paths.png"),
) -> None:
    """Execute the step-by-step Flex-Algo simulation trace and save comparison plot."""
    topo = generate_waxman_topology(
        num_routers=num_routers,
        excluded_pct=excluded_pct,
        support_pct=support_pct,
        seed=seed,
    )
    fads = get_active_fads(num_algos)
    res = evaluate_topology(topo, fads)

    print("=" * 72)
    print("SR-MPLS FLEXIBLE ALGORITHM (FLEX-ALGO) LIVE SIMULATOR DEMO")
    print("=" * 72)
    print(
        f"Config: N={topo.num_routers} routers, |E|={topo.num_links} links "
        f"(avg deg={topo.average_degree:.2f}), seed={seed}, #Flex-Algos={num_algos}, "
        f"excluded={excluded_pct*100:.0f}%, support={support_pct*100:.0f}%"
    )

    print("\n[1] LINK TOPOLOGY TABLE (first 15 links shown)")
    print(f"{'Link':<10} {'IGP Cost':>8} {'Delay(ms)':>10} {'Colour':>8}")
    for link in topo.links[:15]:
        print(f"({link.u:>2},{link.v:>2})   {link.igp_cost:>8} {link.delay:>10.2f} {link.colour:>8}")
    if topo.num_links > 15:
        print(f"... ({topo.num_links - 15} more links)")

    print("\n[2] ACTIVE FLEXIBLE ALGORITHM DEFINITIONS (FADs)")
    for fad in fads:
        excl = ",".join(sorted(fad.exclude_colors)) if fad.exclude_colors else "none"
        print(
            f"  Algo {fad.algo_id:>3}: metric={fad.metric_type:<8} | "
            f"exclude={excl:<6} | participants={topo.participants(fad.algo_id)}"
        )

    print("\n[3] PER-ALGORITHM PRUNED TOPOLOGY & REACHABILITY")
    for fad in fads:
        pruned = res.pruned_topologies[fad.algo_id]
        comps = connected_components_bfs(pruned)
        am = res.algo_metrics[fad.algo_id]
        print(
            f"  Algo {fad.algo_id:>3}: active_nodes={pruned.num_active_nodes}/{topo.num_routers}, "
            f"active_links={pruned.num_active_links}/{topo.num_links} "
            f"(removed_colour={len(pruned.removed_links_by_colour)}, "
            f"removed_support={len(pruned.removed_links_by_support)}), "
            f"components={len(comps)}, "
            f"reach_part={am.reachability_participants_pct:.1f}%, "
            f"reach_net={am.reachability_network_pct:.1f}%"
        )

    chosen_src, chosen_dst = _pick_demo_pair(res, src, dst)
    print(f"\n[4] PATH COMPARISON FOR PAIR {chosen_src} -> {chosen_dst}")
    sp_counts = count_algo0_shortest_paths(topo, res.spf_results[DEFAULT_ALGO_ID])
    cost_lookup = {k: v.igp_cost for k, v in topo.link_lookup().items()}

    for fad in fads:
        spf_r = res.spf_results[fad.algo_id]
        if chosen_src not in spf_r.paths or chosen_dst not in spf_r.paths[chosen_src]:
            print(f"  Algo {fad.algo_id:>3}: UNREACHABLE")
            continue
        p = spf_r.paths[chosen_src][chosen_dst]
        d = spf_r.path_delays[chosen_src][chosen_dst]
        c = spf_r.path_costs[chosen_src][chosen_dst]
        extra = ""
        if fad.algo_id != 0:
            enc = encode_path_algo0(
                path=p,
                algo_id=fad.algo_id,
                link_lookup=cost_lookup,
                algo0_spf=res.spf_results[DEFAULT_ALGO_ID],
                sp_counts=sp_counts,
                sid_table=res.sid_table,
            )
            seg_str = ", ".join(
                f"{'N' if s.kind == 'node' else 'Adj'}({s.label})" for s in enc.segment_list
            )
            extra = f" | Algo-0 stack=[{seg_str}] (saved {enc.sids_saved} SIDs)"
        print(
            f"  Algo {fad.algo_id:>3}: path={'->'.join(map(str, p)):<18} "
            f"delay={d:>6.2f} ms, cost={c:>3}{extra}"
        )

    print("\n[5] PREFIX-SID ALLOCATION TABLE (first 6 routers)")
    for r in topo.routers[:6]:
        sids = res.sid_table.sids_for_router(r)
        sid_str = ", ".join(f"A{aid}:{lbl}" for aid, lbl in sids.items())
        print(f"  Router {r:>2}: {sid_str}")

    print(f"\n[6] LFIB ENTRIES AT ROUTER {chosen_src} (first 10 entries)")
    st_src = res.state_report.per_router[chosen_src]
    print(f"{'Algo':>5} {'Dest':>5} {'Prefix-SID':>11} {'Next-Hop':>9} {'Cost':>6} {'Delay(ms)':>10}")
    for entry in st_src.entries[:10]:
        print(
            f"{entry.algo_id:>5} {entry.dest_router:>5} {entry.prefix_sid:>11} "
            f"{entry.next_hop:>9} {entry.path_cost:>6} {entry.path_delay:>10.2f}"
        )
    if len(st_src.entries) > 10:
        print(f"  ... ({len(st_src.entries) - 10} more LFIB entries at Router {chosen_src})")

    print("\n[7] PER-ROUTER STATE COUNTERS (PREFIX LFIB / ADJ / TOTAL / SPF RUNS)")
    print(f"{'Router':>6} {'Algos':>16} {'Prefix-LFIB':>12} {'Adj-SID':>8} {'Total-LFIB':>11} {'SPF-Runs':>9}")
    for r in topo.routers:
        st = res.state_report.per_router[r]
        algos_s = ",".join(str(a) for a in st.supported_algos)
        print(
            f"{r:>6} {algos_s:>16} {st.prefix_lfib_entries:>12} "
            f"{st.adj_lfib_entries:>8} {st.total_lfib_entries:>11} {st.spf_runs:>9}"
        )

    _save_demo_figure(res, chosen_src, chosen_dst, out_fig)
    print(f"\nSaved comparison topology plot -> {out_fig}")


def main() -> None:
    """Parse CLI arguments and launch ``run_demo``."""
    parser = argparse.ArgumentParser(description="Interactive SR-MPLS Flex-Algo CLI Demo")
    parser.add_argument("--seed", type=int, default=42, help="PRNG seed (default: 42)")
    parser.add_argument("--algos", type=int, default=2, choices=[0, 1, 2, 4], help="Number of Flex-Algos")
    parser.add_argument("--excluded", type=float, default=0.15, help="Fraction of excluded links per colour")
    parser.add_argument("--support", type=float, default=0.75, help="Fraction of routers supporting Flex-Algo")
    parser.add_argument("--routers", type=int, default=12, help="Number of routers (default: 12)")
    parser.add_argument("--src", type=int, default=None, help="Source router ID")
    parser.add_argument("--dst", type=int, default=None, help="Destination router ID")
    parser.add_argument("--out-fig", type=Path, default=Path("figures/demo_paths.png"), help="Output PNG path")
    args = parser.parse_args()

    run_demo(
        seed=args.seed,
        num_algos=args.algos,
        excluded_pct=args.excluded,
        support_pct=args.support,
        num_routers=args.routers,
        src=args.src,
        dst=args.dst,
        out_fig=args.out_fig,
    )


if __name__ == "__main__":
    main()
