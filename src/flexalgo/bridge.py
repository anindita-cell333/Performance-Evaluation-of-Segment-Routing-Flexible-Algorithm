"""JSON bridge CLI exposing the authoritative Python Flex-Algo simulator to the Go backend.

Does not duplicate any routing or protocol logic and does not import NetworkX.
All computations delegate directly to ``flexalgo`` core and bonus modules.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from flexalgo.experiments import build_validation_6node_topology
from flexalgo.fad import DEFAULT_ALGO_ID, get_active_fads
from flexalgo.metrics import evaluate_topology
from flexalgo.pruning import connected_components_bfs
from flexalgo.segments import count_algo0_shortest_paths, encode_path_algo0
from flexalgo.topology import Topology, generate_waxman_topology

MIN_SIM_ROUTERS: int = 10
MAX_SIM_ROUTERS: int = 30
VALID_FLEX_COUNTS: tuple[int, ...] = (0, 1, 2, 4)


def _explain_unreachable(topology: Topology, algo_id: int, src: int, dst: int) -> dict[str, str]:
    """Return structured reason why ``(src, dst)`` is unreachable in ``algo_id``."""
    src_ok = topology.supports(src, algo_id)
    dst_ok = topology.supports(dst, algo_id)
    if not src_ok and not dst_ok:
        return {
            "code": "both_unsupported",
            "message": f"Neither router R{src} nor router R{dst} supports Algo {algo_id}.",
        }
    if not src_ok:
        return {
            "code": "src_unsupported",
            "message": f"Source router R{src} does not support Algo {algo_id}.",
        }
    if not dst_ok:
        return {
            "code": "dst_unsupported",
            "message": f"Destination router R{dst} does not support Algo {algo_id}.",
        }
    return {
        "code": "partitioned",
        "message": (
            f"Both R{src} and R{dst} support Algo {algo_id}, but pruning unsupported "
            f"transit routers and excluded links partitioned them into separate components."
        ),
    }


def _serialize_simulation(
    topo: Topology,
    num_flex_algos: int,
    excluded_pct: float,
    support_pct: float,
    source_tag: str,
) -> dict[str, Any]:
    """Run ``evaluate_topology`` + B1 segment encoding and serialize to JSON-safe dict."""
    fads = get_active_fads(num_flex_algos)
    res = evaluate_topology(topo, fads)
    algo0_spf = res.spf_results[DEFAULT_ALGO_ID]
    sp_counts = count_algo0_shortest_paths(topo, algo0_spf)
    cost_lookup = {k: v.igp_cost for k, v in topo.link_lookup().items()}

    routers_out: list[dict[str, Any]] = []
    lfib_by_router: dict[str, list[dict[str, Any]]] = {}
    for r in topo.routers:
        st = res.state_report.per_router[r]
        x, y = topo.positions[r]
        routers_out.append(
            {
                "id": r,
                "x": round(x, 6),
                "y": round(y, 6),
                "supported_algos": list(st.supported_algos),
                "sids": {str(aid): lbl for aid, lbl in res.sid_table.sids_for_router(r).items()},
                "prefix_lfib_entries": st.prefix_lfib_entries,
                "adj_lfib_entries": st.adj_lfib_entries,
                "total_lfib_entries": st.total_lfib_entries,
                "spf_runs": st.spf_runs,
                "per_algo_prefix_entries": {
                    str(aid): cnt for aid, cnt in st.per_algo_prefix_entries.items()
                },
            }
        )
        lfib_by_router[str(r)] = [
            {
                "algo_id": e.algo_id,
                "dest_router": e.dest_router,
                "prefix_sid": e.prefix_sid,
                "next_hop": e.next_hop,
                "path_cost": e.path_cost,
                "path_delay": round(e.path_delay, 4),
            }
            for e in st.entries
        ]

    links_out = [
        {
            "u": link.u,
            "v": link.v,
            "igp_cost": link.igp_cost,
            "delay": round(link.delay, 4),
            "colour": link.colour,
        }
        for link in topo.links
    ]

    fads_out: list[dict[str, Any]] = []
    algorithms_out: dict[str, Any] = {}
    for fad in fads:
        pruned = res.pruned_topologies[fad.algo_id]
        comps = connected_components_bfs(pruned)
        am = res.algo_metrics[fad.algo_id]
        spf_r = res.spf_results[fad.algo_id]

        fads_out.append(
            {
                "algo_id": fad.algo_id,
                "name": fad.name,
                "metric_type": fad.metric_type,
                "exclude_colors": sorted(fad.exclude_colors),
                "description": fad.description,
                "participants": list(pruned.active_nodes),
                "active_links_count": pruned.num_active_links,
                "removed_nodes": list(pruned.removed_nodes),
                "removed_links_by_colour": [[e.u, e.v] for e in pruned.removed_links_by_colour],
                "removed_links_by_support": [[e.u, e.v] for e in pruned.removed_links_by_support],
                "num_components": len(comps),
                "components": [list(c) for c in comps],
            }
        )

        paths_map: dict[str, dict[str, Any]] = {}
        unreachable_map: dict[str, dict[str, Any]] = {}
        for src in topo.routers:
            src_paths: dict[str, Any] = {}
            src_unreach: dict[str, Any] = {}
            for dst in topo.routers:
                if src == dst:
                    continue
                if src in spf_r.paths and dst in spf_r.paths[src]:
                    path = spf_r.paths[src][dst]
                    dest_sid = res.sid_table.get_prefix_sid(dst, fad.algo_id)
                    seg_items: list[dict[str, Any]] = []
                    sids_saved = 0
                    if fad.algo_id == DEFAULT_ALGO_ID:
                        seg_items = [
                            {
                                "kind": "node",
                                "label": dest_sid,
                                "router_id": dst,
                                "from_router": None,
                            }
                        ]
                    else:
                        enc = encode_path_algo0(
                            path=path,
                            algo_id=fad.algo_id,
                            link_lookup=cost_lookup,
                            algo0_spf=algo0_spf,
                            sp_counts=sp_counts,
                            sid_table=res.sid_table,
                        )
                        sids_saved = enc.sids_saved
                        seg_items = [
                            {
                                "kind": s.kind,
                                "label": s.label,
                                "router_id": s.router_id,
                                "from_router": s.from_router,
                            }
                            for s in enc.segment_list
                        ]
                    src_paths[str(dst)] = {
                        "path": list(path),
                        "delay_ms": round(spf_r.path_delays[src][dst], 4),
                        "igp_cost": spf_r.path_costs[src][dst],
                        "next_hop": spf_r.next_hops[src][dst],
                        "dest_sid": dest_sid,
                        "algo0_segment_list": seg_items,
                        "sids_saved": sids_saved,
                    }
                else:
                    src_unreach[str(dst)] = _explain_unreachable(topo, fad.algo_id, src, dst)
            paths_map[str(src)] = src_paths
            unreachable_map[str(src)] = src_unreach

        algorithms_out[str(fad.algo_id)] = {
            "algo_id": fad.algo_id,
            "metric_type": am.metric_type,
            "num_participants": am.num_participants,
            "reachable_pairs": am.reachable_pairs,
            "participant_pairs": am.participant_pairs,
            "total_network_pairs": am.total_network_pairs,
            "reachability_participants_pct": round(am.reachability_participants_pct, 4),
            "reachability_network_pct": round(am.reachability_network_pct, 4),
            "num_components": am.num_components,
            "comparable_pairs": am.comparable_pairs,
            "mean_delay_ms": round(am.mean_delay_ms, 4),
            "mean_algo0_delay_ms": round(am.mean_algo0_delay_ms, 4),
            "mean_delay_reduction_pct": round(am.mean_delay_reduction_pct, 4),
            "mean_delay_reduction_ms": round(am.mean_delay_reduction_ms, 4),
            "mean_cost_penalty_pct": round(am.mean_cost_penalty_pct, 4),
            "paths": paths_map,
            "unreachable_reasons": unreachable_map,
        }

    return {
        "source": source_tag,
        "config": {
            "seed": topo.seed,
            "num_routers": topo.num_routers,
            "num_links": topo.num_links,
            "avg_degree": round(topo.average_degree, 4),
            "num_flex_algos": num_flex_algos,
            "excluded_pct": excluded_pct,
            "support_pct": support_pct,
        },
        "state_summary": {
            "mean_prefix_lfib": round(res.state_report.mean_prefix_lfib, 4),
            "min_prefix_lfib": res.state_report.min_prefix_lfib,
            "max_prefix_lfib": res.state_report.max_prefix_lfib,
            "mean_adj_lfib": round(res.state_report.mean_adj_lfib, 4),
            "mean_total_lfib": round(res.state_report.mean_total_lfib, 4),
            "mean_spf_runs": round(res.state_report.mean_spf_runs, 4),
        },
        "routers": routers_out,
        "links": links_out,
        "fads": fads_out,
        "algorithms": algorithms_out,
        "lfib": lfib_by_router,
    }


def simulate_payload(
    seed: int = 42,
    num_routers: int = 12,
    num_flex_algos: int = 2,
    excluded_pct: float = 0.15,
    support_pct: float = 0.75,
) -> dict[str, Any]:
    """Validate parameters, run Waxman Flex-Algo simulation, and return JSON dict."""
    if seed < 0 or seed > 2_147_483_647:
        raise ValueError(f"seed must be in [0, 2147483647], got {seed}")
    if num_routers < MIN_SIM_ROUTERS or num_routers > MAX_SIM_ROUTERS:
        raise ValueError(
            f"num_routers must be in [{MIN_SIM_ROUTERS}, {MAX_SIM_ROUTERS}], got {num_routers}"
        )
    if num_flex_algos not in VALID_FLEX_COUNTS:
        raise ValueError(
            f"num_flex_algos must be one of {VALID_FLEX_COUNTS}, got {num_flex_algos}"
        )
    if not (0.0 <= excluded_pct <= 0.45):
        raise ValueError(f"excluded_pct must be in [0.0, 0.45], got {excluded_pct}")
    if not (0.0 <= support_pct <= 1.0):
        raise ValueError(f"support_pct must be in [0.0, 1.0], got {support_pct}")

    topo = generate_waxman_topology(
        num_routers=num_routers,
        excluded_pct=excluded_pct,
        support_pct=support_pct,
        seed=seed,
    )
    return _serialize_simulation(
        topo=topo,
        num_flex_algos=num_flex_algos,
        excluded_pct=excluded_pct,
        support_pct=support_pct,
        source_tag="live_python_simulation",
    )


def validate_6node_payload() -> dict[str, Any]:
    """Run the hand-checkable 6-node baseline topology and return expected vs. actual."""
    topo = build_validation_6node_topology()
    sim = _serialize_simulation(
        topo=topo,
        num_flex_algos=2,
        excluded_pct=0.125,
        support_pct=5 / 6,
        source_tag="live_6node_validation",
    )
    expected = {
        "0": {"path_0_3": [0, 5, 3], "cost": 4, "delay_ms": 2.0, "r0_lfib": 5, "r5_lfib": 5, "r0_spf": 3, "r5_spf": 2},
        "128": {"path_0_3": [0, 4, 3], "cost": 20, "delay_ms": 4.0, "r0_lfib": 4, "r5_lfib": 0, "r0_spf": 3, "r5_spf": 2},
        "129": {"path_0_3": [0, 1, 2, 3], "cost": 6, "delay_ms": 30.0, "r0_lfib": 5, "r5_lfib": 5, "r0_spf": 3, "r5_spf": 2},
    }
    checks: list[dict[str, Any]] = []
    r0 = next(r for r in sim["routers"] if r["id"] == 0)
    r5 = next(r for r in sim["routers"] if r["id"] == 5)
    for aid, exp in expected.items():
        actual_p = sim["algorithms"][aid]["paths"]["0"]["3"]
        passed = (
            actual_p["path"] == exp["path_0_3"]
            and actual_p["igp_cost"] == exp["cost"]
            and abs(actual_p["delay_ms"] - exp["delay_ms"]) < 1e-6
            and r0["per_algo_prefix_entries"][aid] == exp["r0_lfib"]
            and r5["per_algo_prefix_entries"][aid] == exp["r5_lfib"]
            and r0["spf_runs"] == exp["r0_spf"]
            and r5["spf_runs"] == exp["r5_spf"]
        )
        checks.append(
            {
                "algo_id": int(aid),
                "expected": exp,
                "actual": {
                    "path_0_3": actual_p["path"],
                    "cost": actual_p["igp_cost"],
                    "delay_ms": actual_p["delay_ms"],
                    "r0_lfib": r0["per_algo_prefix_entries"][aid],
                    "r5_lfib": r5["per_algo_prefix_entries"][aid],
                    "r0_spf": r0["spf_runs"],
                    "r5_spf": r5["spf_runs"],
                },
                "passed": passed,
            }
        )
    return {
        "all_passed": all(c["passed"] for c in checks),
        "checks": checks,
        "simulation": sim,
    }


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for Go backend subprocess execution."""
    parser = argparse.ArgumentParser(description="Flex-Algo Python JSON bridge")
    sub = parser.add_subparsers(dest="command", required=True)

    p_sim = sub.add_parser("simulate", help="Run interactive Flex-Algo simulation")
    p_sim.add_argument("--seed", type=int, default=42)
    p_sim.add_argument("--routers", type=int, default=12)
    p_sim.add_argument("--algos", type=int, default=2)
    p_sim.add_argument("--excluded", type=float, default=0.15)
    p_sim.add_argument("--support", type=float, default=0.75)

    sub.add_parser("validate-6node", help="Run hand-checkable 6-node validation")

    args = parser.parse_args(argv)
    try:
        if args.command == "simulate":
            payload = simulate_payload(
                seed=args.seed,
                num_routers=args.routers,
                num_flex_algos=args.algos,
                excluded_pct=args.excluded,
                support_pct=args.support,
            )
        else:
            payload = validate_6node_payload()
    except ValueError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2

    print(json.dumps(payload))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
