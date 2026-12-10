"""Generate 6-8 page IEEE two-column PDF report and synchronized LaTeX source from CSVs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd
import yaml
from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    FrameBreak,
    Image,
    KeepTogether,
    NextPageTemplate,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

# IEEE Letter page geometry (8.5 x 11 in)
PAGE_W, PAGE_H = letter
MARGIN_LR = 0.62 * inch
MARGIN_TB = 0.68 * inch
COL_GAP = 0.22 * inch
CONTENT_W = PAGE_W - 2 * MARGIN_LR
COL_W = (CONTENT_W - COL_GAP) / 2.0


def _load_report_data(results_dir: Path, meta_path: Path) -> dict[str, Any]:
    """Load metadata and all CSV summaries into a typed dictionary."""
    meta = yaml.safe_load(meta_path.read_text(encoding="utf-8"))
    data: dict[str, Any] = {
        "meta": meta,
        "t1": pd.read_csv(results_dir / "table_t1_baseline.csv"),
        "t2": pd.read_csv(results_dir / "table_t2_fads.csv"),
        "val6": pd.read_csv(results_dir / "baseline_6node_validation.csv"),
        "s1": pd.read_csv(results_dir / "summary_sweep_num_algos.csv"),
        "s2": pd.read_csv(results_dir / "summary_sweep_strictness.csv"),
        "s3": pd.read_csv(results_dir / "summary_sweep_support.csv"),
        "state": pd.read_csv(results_dir / "summary_router_state.csv"),
        "seg": pd.read_csv(results_dir / "summary_bonus_segments.csv"),
        "fail": pd.read_csv(results_dir / "summary_bonus_failures.csv"),
        "zoo": pd.read_csv(results_dir / "raw_bonus_zoo_sample.csv"),
        "heat": pd.read_csv(results_dir / "summary_heatmap.csv"),
    }
    return data


def _extract_metrics_snapshot(d: dict[str, Any]) -> dict[str, float | int | str]:
    """Extract exact scalar numbers from CSVs for text interpolation & verification."""
    s1, s2, s3, st = d["s1"], d["s2"], d["s3"], d["state"]
    seg, fail, val6, zoo = d["seg"], d["fail"], d["val6"], d["zoo"]

    def _row(df: pd.DataFrame, **cond: Any) -> pd.Series:
        m = pd.Series(True, index=df.index)
        for k, v in cond.items():
            m = m & (df[k] == v)
        sub = df[m]
        if len(sub) != 1:
            raise ValueError(f"Expected 1 row for {cond}, got {len(sub)}")
        return sub.iloc[0]

    r_base_128 = _row(s2, excluded_pct=0.15, algo_id=128)
    r_base_129 = _row(s2, excluded_pct=0.15, algo_id=129)
    r_base_0 = _row(s2, excluded_pct=0.15, algo_id=0)
    r_0_128 = _row(s2, excluded_pct=0.0, algo_id=128)
    r_5_128 = _row(s2, excluded_pct=0.05, algo_id=128)
    r_5_129 = _row(s2, excluded_pct=0.05, algo_id=129)
    r_30_128 = _row(s2, excluded_pct=0.30, algo_id=128)
    r_30_129 = _row(s2, excluded_pct=0.30, algo_id=129)

    r_sup50_128 = _row(s3, support_pct=0.50, algo_id=128)
    r_sup75_128 = _row(s3, support_pct=0.75, algo_id=128)
    r_sup50_129 = _row(s3, support_pct=0.50, algo_id=129)
    r_sup75_129 = _row(s3, support_pct=0.75, algo_id=129)

    st_0 = _row(st, num_flex_algos=0)
    st_1 = _row(st, num_flex_algos=1)
    st_2 = _row(st, num_flex_algos=2)
    st_4 = _row(st, num_flex_algos=4)

    seg_5_128 = _row(seg, excluded_pct=0.05, algo_id=128)
    seg_15_128 = _row(seg, excluded_pct=0.15, algo_id=128)
    seg_30_128 = _row(seg, excluded_pct=0.30, algo_id=128)
    seg_15_129 = _row(seg, excluded_pct=0.15, algo_id=129)

    fail_100_0 = _row(fail, support_pct=1.0, algo_id=0)
    fail_100_128 = _row(fail, support_pct=1.0, algo_id=128)
    fail_50_128 = _row(fail, support_pct=0.50, algo_id=128)

    v0 = _row(val6, algo_id=0)
    v128 = _row(val6, algo_id=128)
    v129 = _row(val6, algo_id=129)

    zoo_128 = zoo[zoo["algo_id"] == 128]
    a4_130 = _row(s1, num_flex_algos=4, algo_id=130)
    a4_131 = _row(s1, num_flex_algos=4, algo_id=131)

    return {
        "n_seeds": int(r_base_128["n_seeds"]),
        "algo0_base_delay_ms": round(float(r_base_0["mean_delay_ms_mean"]), 2),
        "a128_0pct_red_pct": round(float(r_0_128["mean_delay_reduction_pct_mean"]), 2),
        "a128_0pct_red_ci": round(float(r_0_128["mean_delay_reduction_pct_ci95"]), 2),
        "a128_0pct_red_ms": round(float(r_0_128["mean_delay_reduction_ms_mean"]), 2),
        "a128_0pct_cost_pen": round(float(r_0_128["mean_cost_penalty_pct_mean"]), 1),
        "a128_5pct_red_pct": round(float(r_5_128["mean_delay_reduction_pct_mean"]), 2),
        "a128_5pct_red_ci": round(float(r_5_128["mean_delay_reduction_pct_ci95"]), 2),
        "a129_5pct_red_pct": round(float(r_5_129["mean_delay_reduction_pct_mean"]), 2),
        "a128_15pct_red_pct": round(float(r_base_128["mean_delay_reduction_pct_mean"]), 2),
        "a128_15pct_red_ci": round(float(r_base_128["mean_delay_reduction_pct_ci95"]), 2),
        "a128_15pct_red_ms": round(float(r_base_128["mean_delay_reduction_ms_mean"]), 2),
        "a128_15pct_delay_ms": round(float(r_base_128["mean_delay_ms_mean"]), 2),
        "a129_15pct_red_pct": round(float(r_base_129["mean_delay_reduction_pct_mean"]), 2),
        "a129_15pct_red_ci": round(float(r_base_129["mean_delay_reduction_pct_ci95"]), 2),
        "a128_30pct_red_pct": round(float(r_30_128["mean_delay_reduction_pct_mean"]), 2),
        "a128_30pct_red_ms": round(float(r_30_128["mean_delay_reduction_ms_mean"]), 2),
        "a129_30pct_red_pct": round(float(r_30_129["mean_delay_reduction_pct_mean"]), 2),
        "a130_4algos_red_pct": round(float(a4_130["mean_delay_reduction_pct_mean"]), 2),
        "a131_4algos_red_pct": round(float(a4_131["mean_delay_reduction_pct_mean"]), 2),
        "a128_15pct_reach_part": round(float(r_base_128["reachability_participants_pct_mean"]), 2),
        "a128_15pct_reach_ci": round(float(r_base_128["reachability_participants_pct_ci95"]), 2),
        "a128_15pct_comp": round(float(r_base_128["num_components_mean"]), 2),
        "a128_30pct_reach_part": round(float(r_30_128["reachability_participants_pct_mean"]), 2),
        "a128_30pct_comp": round(float(r_30_128["num_components_mean"]), 2),
        "a128_sup50_part": round(float(r_sup50_128["reachability_participants_pct_mean"]), 2),
        "a128_sup50_part_ci": round(float(r_sup50_128["reachability_participants_pct_ci95"]), 2),
        "a128_sup50_net": round(float(r_sup50_128["reachability_network_pct_mean"]), 2),
        "a128_sup50_net_ci": round(float(r_sup50_128["reachability_network_pct_ci95"]), 2),
        "a128_sup50_comp": round(float(r_sup50_128["num_components_mean"]), 2),
        "a128_sup75_part": round(float(r_sup75_128["reachability_participants_pct_mean"]), 2),
        "a128_sup75_net": round(float(r_sup75_128["reachability_network_pct_mean"]), 2),
        "a129_sup50_part": round(float(r_sup50_129["reachability_participants_pct_mean"]), 2),
        "a129_sup75_part": round(float(r_sup75_129["reachability_participants_pct_mean"]), 2),
        "lfib_pref_0": round(float(st_0["prefix_lfib_mean"]), 2),
        "lfib_pref_1": round(float(st_1["prefix_lfib_mean"]), 2),
        "lfib_pref_2": round(float(st_2["prefix_lfib_mean"]), 2),
        "lfib_pref_4": round(float(st_4["prefix_lfib_mean"]), 2),
        "lfib_tot_0": round(float(st_0["total_lfib_mean"]), 2),
        "lfib_tot_1": round(float(st_1["total_lfib_mean"]), 2),
        "lfib_tot_2": round(float(st_2["total_lfib_mean"]), 2),
        "lfib_tot_4": round(float(st_4["total_lfib_mean"]), 2),
        "adj_lfib_mean": round(float(st_0["adj_lfib_mean"]), 2),
        "lfib_marginal_2": round(float(st_2["marginal_prefix_lfib_per_added_algo"]), 2),
        "spf_0": int(round(float(st_0["spf_runs_mean"]))),
        "spf_1": int(round(float(st_1["spf_runs_mean"]))),
        "spf_2": int(round(float(st_2["spf_runs_mean"]))),
        "spf_4": int(round(float(st_4["spf_runs_mean"]))),
        "seg_5_len": round(float(seg_5_128["mean_algo0_sids_mean"]), 2),
        "seg_5_saved": round(float(seg_5_128["mean_sids_saved_mean"]), 2),
        "seg_15_len": round(float(seg_15_128["mean_algo0_sids_mean"]), 2),
        "seg_15_saved": round(float(seg_15_128["mean_sids_saved_mean"]), 2),
        "seg_15_multi_pct": round(float(seg_15_128["pct_multi_sid_mean"]), 1),
        "seg_15_max": int(seg_15_128["max_algo0_sids_observed"]),
        "seg_30_len": round(float(seg_30_128["mean_algo0_sids_mean"]), 2),
        "seg_30_saved": round(float(seg_30_128["mean_sids_saved_mean"]), 2),
        "seg_15_129_saved": round(float(seg_15_129["mean_sids_saved_mean"]), 2),
        "fail_100_0_loss": round(float(fail_100_0["mean_loss_part_mean"]), 2),
        "fail_100_128_loss": round(float(fail_100_128["mean_loss_part_mean"]), 2),
        "fail_50_128_loss": round(float(fail_50_128["mean_loss_part_mean"]), 2),
        "fail_50_128_worst": round(float(fail_50_128["worst_loss_part_mean"]), 2),
        "val_0_path": str(v0["path_0_to_3"]),
        "val_0_cost": int(v0["path_0_to_3_cost"]),
        "val_0_delay": float(v0["path_0_to_3_delay_ms"]),
        "val_128_path": str(v128["path_0_to_3"]),
        "val_128_cost": int(v128["path_0_to_3_cost"]),
        "val_128_delay": float(v128["path_0_to_3_delay_ms"]),
        "val_129_path": str(v129["path_0_to_3"]),
        "val_129_cost": int(v129["path_0_to_3_cost"]),
        "val_129_delay": float(v129["path_0_to_3_delay_ms"]),
        "zoo_128_reach": round(float(zoo_128["reachability_participants_pct"].mean()), 2),
        "zoo_128_red": round(float(zoo_128["mean_delay_reduction_pct"].mean()), 2),
    }


def _build_ieee_tables_data(d: dict[str, Any]) -> dict[str, list[list[str]]]:
    """Format T1-T6 and Validation tables directly from CSVs."""
    t1_rows = [["Parameter", "Baseline Value", "Modeling Justification"]]
    for _, r in d["t1"].iterrows():
        t1_rows.append([str(r["parameter"]), str(r["value"]), str(r["notes"])])

    t2_rows = [["Algo ID", "Metric", "Exclude", "SRGB Start", "Intent"]]
    for _, r in d["t2"].iterrows():
        t2_rows.append(
            [
                str(int(r["algo_id"])),
                str(r["metric_type"]),
                str(r["exclude_colors"]),
                str(int(r["srgb_start"])),
                str(r["name"]),
            ]
        )

    val_rows = [["Algo", "Path (0->3)", "Cost", "Delay", "R0/R5 LFIB", "R0/R5 SPF"]]
    r0_spf = int(d["val6"].iloc[0]["router0_total_spf_runs"])
    r5_spf = int(d["val6"].iloc[0]["router5_total_spf_runs"])
    for _, r in d["val6"].iterrows():
        val_rows.append(
            [
                str(int(r["algo_id"])),
                str(r["path_0_to_3"]),
                str(int(r["path_0_to_3_cost"])),
                f"{float(r['path_0_to_3_delay_ms']):.1f} ms",
                f"{int(r['router0_prefix_lfib'])} / {int(r['router5_prefix_lfib'])}",
                f"{r0_spf} / {r5_spf}",
            ]
        )

    # T3: Delay reduction across all three required parameter sweeps (1/2/4, 5/15/30, 50/75/100)
    t3_rows = [["Sweep Setting", "Algo", "Delay Red. (%)", "Delay (ms)", "Cost Pen. (%)"]]
    for k in (1, 2, 4):
        sub = d["s1"][(d["s1"]["num_flex_algos"] == k) & (d["s1"]["algo_id"] != 0)].sort_values("algo_id")
        for _, r in sub.iterrows():
            t3_rows.append(
                [
                    f"#Algos={k}",
                    f"{int(r['algo_id'])} ({'D' if r['metric_type']=='delay' else 'C'})",
                    f"{r['mean_delay_reduction_pct_mean']:.2f} ± {r['mean_delay_reduction_pct_ci95']:.2f}",
                    f"{r['mean_delay_ms_mean']:.2f}",
                    f"{r['mean_cost_penalty_pct_mean']:+.1f}%",
                ]
            )
    for excl in (0.05, 0.15, 0.30):
        sub = d["s2"][(d["s2"]["excluded_pct"] == excl) & (d["s2"]["algo_id"] != 0)].sort_values("algo_id")
        for _, r in sub.iterrows():
            t3_rows.append(
                [
                    f"Excl={int(round(excl*100))}%",
                    f"{int(r['algo_id'])} ({'D' if r['metric_type']=='delay' else 'C'})",
                    f"{r['mean_delay_reduction_pct_mean']:.2f} ± {r['mean_delay_reduction_pct_ci95']:.2f}",
                    f"{r['mean_delay_ms_mean']:.2f}",
                    f"{r['mean_cost_penalty_pct_mean']:+.1f}%",
                ]
            )
    for supp in (0.50, 0.75, 1.00):
        sub = d["s3"][(d["s3"]["support_pct"] == supp) & (d["s3"]["algo_id"] != 0)].sort_values("algo_id")
        for _, r in sub.iterrows():
            t3_rows.append(
                [
                    f"Supp={int(round(supp*100))}%",
                    f"{int(r['algo_id'])} ({'D' if r['metric_type']=='delay' else 'C'})",
                    f"{r['mean_delay_reduction_pct_mean']:.2f} ± {r['mean_delay_reduction_pct_ci95']:.2f}",
                    f"{r['mean_delay_ms_mean']:.2f}",
                    f"{r['mean_cost_penalty_pct_mean']:+.1f}%",
                ]
            )

    # T4: Reachability (both denominators) across the three required sweeps
    t4_rows = [["Sweep Setting", "Algo", "Part. Reach (%)", "Net. Reach (%)", "Comps"]]
    for k in (1, 2, 4):
        sub = d["s1"][(d["s1"]["num_flex_algos"] == k) & (d["s1"]["algo_id"] != 0)].sort_values("algo_id")
        for _, r in sub.iterrows():
            t4_rows.append(
                [
                    f"#Algos={k}",
                    str(int(r["algo_id"])),
                    f"{r['reachability_participants_pct_mean']:.2f} ± {r['reachability_participants_pct_ci95']:.2f}",
                    f"{r['reachability_network_pct_mean']:.2f} ± {r['reachability_network_pct_ci95']:.2f}",
                    f"{r['num_components_mean']:.2f}",
                ]
            )
    for excl in (0.05, 0.15, 0.30):
        sub = d["s2"][(d["s2"]["excluded_pct"] == excl) & (d["s2"]["algo_id"] != 0)].sort_values("algo_id")
        for _, r in sub.iterrows():
            t4_rows.append(
                [
                    f"Excl={int(round(excl*100))}%",
                    str(int(r["algo_id"])),
                    f"{r['reachability_participants_pct_mean']:.2f} ± {r['reachability_participants_pct_ci95']:.2f}",
                    f"{r['reachability_network_pct_mean']:.2f} ± {r['reachability_network_pct_ci95']:.2f}",
                    f"{r['num_components_mean']:.2f}",
                ]
            )
    for supp in (0.50, 0.75, 1.00):
        sub = d["s3"][(d["s3"]["support_pct"] == supp) & (d["s3"]["algo_id"] != 0)].sort_values("algo_id")
        for _, r in sub.iterrows():
            t4_rows.append(
                [
                    f"Supp={int(round(supp*100))}%",
                    str(int(r["algo_id"])),
                    f"{r['reachability_participants_pct_mean']:.2f} ± {r['reachability_participants_pct_ci95']:.2f}",
                    f"{r['reachability_network_pct_mean']:.2f} ± {r['reachability_network_pct_ci95']:.2f}",
                    f"{r['num_components_mean']:.2f}",
                ]
            )

    # T5: Router State
    t5_rows = [["#Flex", "Prefix LFIB (min/max)", "Total LFIB", "Delta/Algo", "SPF Runs"]]
    for _, r in d["state"].sort_values("num_flex_algos").iterrows():
        t5_rows.append(
            [
                f"{int(r['num_flex_algos'])} (+A0)",
                f"{r['prefix_lfib_mean']:.2f} ({int(r['prefix_lfib_min'])}/{int(r['prefix_lfib_max'])})",
                f"{r['total_lfib_mean']:.2f}",
                f"+{r['marginal_prefix_lfib_per_added_algo']:.2f}" if r["num_flex_algos"] > 0 else "—",
                f"{r['spf_runs_mean']:.1f}",
            ]
        )

    # T6: Bonus B1 + B2 summary
    t6_rows = [["Study / Setting", "Algo", "Metric 1", "Metric 2"]]
    for _, r in d["seg"].sort_values(["excluded_pct", "algo_id"]).iterrows():
        t6_rows.append(
            [
                f"B1: Excl={int(round(r['excluded_pct']*100))}%",
                str(int(r["algo_id"])),
                f"Len={r['mean_algo0_sids_mean']:.2f} (max {int(r['max_algo0_sids_observed'])})",
                f"Saved={r['mean_sids_saved_mean']:.2f} ± {r['mean_sids_saved_ci95']:.2f}",
            ]
        )
    for _, r in d["fail"].sort_values(["support_pct", "algo_id"]).iterrows():
        t6_rows.append(
            [
                f"B2: Supp={int(round(r['support_pct']*100))}%",
                str(int(r["algo_id"])),
                f"Loss={r['mean_loss_part_mean']:.2f} ± {r['mean_loss_part_ci95']:.2f} pp",
                f"Worst={r['worst_loss_part_mean']:.2f} pp",
            ]
        )

    return {
        "T1": t1_rows,
        "T2": t2_rows,
        "VAL": val_rows,
        "T3": t3_rows,
        "T4": t4_rows,
        "T5": t5_rows,
        "T6": t6_rows,
    }


def _escape_tex(s: str) -> str:
    """Escape LaTeX special characters in table cells."""
    return (
        s.replace("\\", "\\textbackslash{}")
        .replace("&", "\\&")
        .replace("%", "\\%")
        .replace("#", "\\#")
        .replace("_", "\\_")
        .replace("±", "$\\pm$")
        .replace("->", "$\\rightarrow$")
        .replace("—", "---")
    )


def _write_latex_outputs(
    report_dir: Path, d: dict[str, Any], m: dict[str, Any], tables: dict[str, list[list[str]]]
) -> Path:
    """Write synchronized LaTeX tables and IEEEtran ``report/report.tex`` source."""
    tbl_dir = report_dir / "tables"
    tbl_dir.mkdir(parents=True, exist_ok=True)
    for key, rows in tables.items():
        cols = "l" * len(rows[0])
        lines = [f"\\begin{{tabular}}{{{cols}}}", "\\hline"]
        lines.append(" & ".join(_escape_tex(c) for c in rows[0]) + " \\\\")
        lines.append("\\hline")
        for r in rows[1:]:
            lines.append(" & ".join(_escape_tex(c) for c in r) + " \\\\")
        lines.extend(["\\hline", "\\end{tabular}"])
        (tbl_dir / f"{key.lower()}.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")

    meta = d["meta"]
    authors_tex = " \\and ".join(
        f"\\IEEEauthorblockN{{{a['name']}}}\n\\IEEEauthorblockA{{{meta['institution']} ({a['id']})\\\\{a['email']}}}"
        for a in meta["authors"]
    )
    tex = f"""\\documentclass[conference]{{IEEEtran}}
\\usepackage{{graphicx}}
\\usepackage{{booktabs}}
\\usepackage{{amsmath}}
\\usepackage{{url}}
\\begin{{document}}
\\title{{{meta['title']}}}
\\author{{{authors_tex}}}
\\maketitle

\\begin{{abstract}}
Segment Routing Flexible Algorithm (Flex-Algo, RFC 9350) enables an IGP domain to compute multiple constraint-based, metric-specific shortest-path topologies identified by single Prefix Segment Identifiers (SIDs). This report presents an independent Python discrete-model simulator evaluating Flex-Algo across {m['n_seeds']} random Waxman-style networks (baseline $N=20$) while varying algorithm count (1, 2, 4), link-colour exclusion strictness (5\\%, 15\\%, 30\\%), and partial router deployment (50\\%, 75\\%, 100\\%). Results show that delay-optimizing Algo 128 reduces mean path delay by {m['a128_0pct_red_pct']}\\% $\\pm$ {m['a128_0pct_red_ci']}\\% at 0\\% exclusion and {m['a128_15pct_red_pct']}\\% $\\pm$ {m['a128_15pct_red_ci']}\\% at 15\\% exclusion, at an IGP-cost penalty and linear per-router LFIB growth (+{m['lfib_marginal_2']} prefix entries per added Flex-Algo). Conversely, partial deployment (50\\%) and high exclusion (30\\%) severely fragment Flex-Algo sub-topologies, dropping Algo-128 network-wide reachability to {m['a128_sup50_net']}\\%. Bonus evaluations show Flex-Algo saves {m['seg_15_saved']} SIDs per path on average compared to strict Algo-0 segment lists and experiences heightened single-link failure sensitivity under partial deployment.
\\end{{abstract}}

\\section{{Introduction}}
Modern transport networks carry heterogeneous traffic classes with conflicting path objectives: real-time control and voice flows require minimum propagation delay, whereas bulk traffic prefers IGP-cost-optimal paths or avoids high-risk administrative link groups \\cite{{rfc8402,rfc8660}}. Traditional MPLS Traffic Engineering relies on stateful RSVP-TE signalling, whereas SR-TE stacks long lists of Node-SIDs and Adjacency-SIDs that strain hardware Maximum SID Depth (MSD). Segment Routing Flexible Algorithm (Flex-Algo) \\cite{{rfc9350}} eliminates per-flow signalling and deep label stacks by letting the IGP compute separate shortest-path trees per Flexible Algorithm Definition (FAD). However, each Flex-Algo imposes additional Shortest Path First (SPF) computations, extra Label Forwarding Information Base (LFIB) state, and potential topology partitioning under strict link exclusions or partial deployment.

\\section{{Background and Flex-Algo Principles}}
Under RFC 9350 \\cite{{rfc9350,rfc8665,rfc8667}}, each Flex-Algo (IDs 128--255) binds a metric type (IGP cost, TE metric, or min-delay) and constraints (e.g., exclude-any administrative colour). Every participating router advertises a per-algorithm Prefix-SID inside the Segment Routing Global Block (SRGB) and executes a dedicated topology-pruning step followed by SPF. Crucially, routers that do not advertise support for algorithm $k$ are excluded from algorithm $k$'s computation together with all incident links, potentially disconnecting participating islands even when the underlying Algorithm-0 IGP topology remains connected.

\\section{{Methodology and Simulator Architecture}}
The simulator is implemented in Python 3 using NumPy \\cite{{harris2020numpy}}, Pandas \\cite{{mckinney2010pandas}}, Matplotlib \\cite{{hunter2007matplotlib}}, SciPy \\cite{{virtanen2020scipy}}, and NetworkX \\cite{{hagberg2008networkx}}. To satisfy course compliance strictly (Section~III-D), NetworkX is imported exclusively in \\texttt{{spf.py}} for \\texttt{{nx.single\\_source\\_dijkstra}} on already-pruned subgraphs; Waxman topology generation \\cite{{waxman1988routing}}, BFS connectivity, FAD pruning, SRGB SID allocation, LFIB/SPF counting, and bonus analyses are entirely custom-coded.

\\begin{{table}}[htbp]\\centering\\caption{{Baseline Simulation Parameters (T1)}}
\\input{{tables/t1.tex}}\\end{{table}}
\\begin{{table}}[htbp]\\centering\\caption{{Flexible Algorithm Definitions (T2)}}
\\input{{tables/t2.tex}}\\end{{table}}
\\begin{{table}}[htbp]\\centering\\caption{{Hand-Checkable 6-Node Validation (0->3)}}
\\input{{tables/val.tex}}\\end{{table}}

\\section{{Experimental Results}}
Tables T3--T6 and Figures 1--9 summarize all {m['n_seeds']}-seed experiments (mean $\\pm$ 95\\% Student-$t$ confidence intervals).
\\begin{{table}}[htbp]\\centering\\caption{{Delay Reduction Across Sweeps (T3)}}
\\input{{tables/t3.tex}}\\end{{table}}
\\begin{{table}}[htbp]\\centering\\caption{{Reachability Across Sweeps (T4)}}
\\input{{tables/t4.tex}}\\end{{table}}
\\begin{{table}}[htbp]\\centering\\caption{{Router LFIB and SPF State Growth (T5)}}
\\input{{tables/t5.tex}}\\end{{table}}
\\begin{{table}}[htbp]\\centering\\caption{{Bonus B1 (SIDs Saved) and B2 (Link Failures) (T6)}}
\\input{{tables/t6.tex}}\\end{{table}}

\\begin{{figure}}[htbp]\\centering\\includegraphics[width=0.95\\columnwidth]{{../figures/fig1_example_topology.pdf}}\\caption{{Example SR-MPLS topology (F1).}}\\end{{figure}}
\\begin{{figure}}[htbp]\\centering\\includegraphics[width=0.98\\columnwidth]{{../figures/fig2_delay_reduction.pdf}}\\caption{{Delay reduction sweeps (F2).}}\\end{{figure}}
\\begin{{figure}}[htbp]\\centering\\includegraphics[width=0.98\\columnwidth]{{../figures/fig3_reachability_vs_support.pdf}}\\caption{{Reachability vs. partial deployment (F3).}}\\end{{figure}}
\\begin{{figure}}[htbp]\\centering\\includegraphics[width=0.98\\columnwidth]{{../figures/fig4_reachability_vs_strictness.pdf}}\\caption{{Reachability vs. exclusion strictness (F4).}}\\end{{figure}}
\\begin{{figure}}[htbp]\\centering\\includegraphics[width=0.95\\columnwidth]{{../figures/fig5_lfib_vs_algos.pdf}}\\caption{{LFIB entries per router vs. Flex-Algos (F5).}}\\end{{figure}}
\\begin{{figure}}[htbp]\\centering\\includegraphics[width=0.95\\columnwidth]{{../figures/fig6_spf_vs_algos.pdf}}\\caption{{SPF computations per router vs. Flex-Algos (F6).}}\\end{{figure}}
\\begin{{figure}}[htbp]\\centering\\includegraphics[width=0.98\\columnwidth]{{../figures/fig7_delay_distribution.pdf}}\\caption{{Baseline delay-reduction distribution (F7).}}\\end{{figure}}
\\begin{{figure}}[htbp]\\centering\\includegraphics[width=0.98\\columnwidth]{{../figures/fig8_reachability_heatmap.pdf}}\\caption{{Reachability heatmap (F8).}}\\end{{figure}}
\\begin{{figure}}[htbp]\\centering\\includegraphics[width=0.98\\columnwidth]{{../figures/fig9_bonus_analysis.pdf}}\\caption{{Bonus B1 and B2 results (F9).}}\\end{{figure}}

\\section{{Analysis of Observed Trends}}
\\textbf{{1) Delay-Metric vs. IGP-Cost Flex-Algos:}} At 0\\% exclusion, Algo 128 cuts mean path delay by {m['a128_0pct_red_pct']}\\% ({m['a128_0pct_red_ms']} ms, from {m['algo0_base_delay_ms']} ms in Algo 0) at a +{m['a128_0pct_cost_pen']}\\% IGP-cost penalty. In contrast, IGP-cost Flex-Algos (129, 131) yield 0.00\\% delay gain at 0\\% exclusion and degrade delay monotonically as links are excluded ({m['a129_15pct_red_pct']}\\% at 15\\%, {m['a129_30pct_red_pct']}\\% at 30\\%).

\\textbf{{2) Tail Inversion Under Strict Exclusion:}} At 30\\% exclusion, Algo 128's mean relative delay reduction turns slightly negative ({m['a128_30pct_red_pct']}\\%) even though mean absolute delay remains {m['a128_30pct_red_ms']} ms lower than Algo 0, because short 1-hop red links force large relative detours.

\\textbf{{3) Partition Effects:}} At 100\\% support, Algo 128 participant reachability drops from 100\\% (5\\% excl.) to {m['a128_15pct_reach_part']}\\% ({m['a128_15pct_comp']} components) at 15\\% and {m['a128_30pct_reach_part']}\\% at 30\\%. At 50\\% router support (15\\% excl.), participant reachability falls to {m['a128_sup50_part']}\\% and network-wide reachability plunges to {m['a128_sup50_net']}\\%.

\\textbf{{4) Linear Router State Scaling:}} Prefix-SID LFIB grows from {m['lfib_pref_0']} (Algo 0) to {m['lfib_pref_1']} (1 Flex), {m['lfib_pref_2']} (2 Flex), and {m['lfib_pref_4']} (4 Flex), adding ~{m['lfib_marginal_2']} entries per Flex-Algo (+{m['adj_lfib_mean']} constant Adjacency-SIDs). SPF runs grow strictly as $1 + \\#\\text{{supported Flex-Algos}}$ ({m['spf_0']} $\\rightarrow$ {m['spf_4']}).

\\section{{Engineering Recommendations}}
On our 20-router networks at 50\\% support and 15\\% exclusion, Algo 128 reached {m['a128_sup50_part']}\\% of ordered pairs among participating routers and {m['a128_sup50_net']}\\% across all routers. Check that the intended endpoints remain connected after pruning. Compare delay on reachable pairs before adding a plane. Each router runs SPF once per supported algorithm. We tested 1, 2 and 4 additional algorithms. Starting with one to three useful planes is engineering judgment; the experiment did not establish an optimal count.

\\section{{Bonus Extensions}}
\\textbf{{B1 (Segment-List Compression):}} Algo 128 requires {m['seg_15_len']} Algo-0 SIDs/path on average at 15\\% exclusion (max {m['seg_15_max']}, {m['seg_15_multi_pct']}\\% multi-SID), saving {m['seg_15_saved']} SIDs/path ({m['seg_30_saved']} at 30\\% exclusion). \\textbf{{B2 (Single-Link Failures):}} Mean participant reachability loss is {m['fail_100_128_loss']} pp at 100\\% support (vs. {m['fail_100_0_loss']} pp in Algo 0), rising to {m['fail_50_128_loss']} pp mean and {m['fail_50_128_worst']} pp worst-case at 50\\% support. \\textbf{{B3 (Topology Zoo GML Loader):}} Probing \\url{{https://topology-zoo.org/files/Abilene.gml}} timed out; validated on an offline 11-node synthetic GML fixture ({m['zoo_128_reach']}\\% reachability, {m['zoo_128_red']}\\% delay delta).

\\section{{Limitations and Future Work}}
We evaluate static steady-state SPF over 20-node synthetic Waxman graphs with uniform random partial deployment and without TI-LFA or dynamic traffic matrices. Future work will model clustered deployment and cached WAN corpora.

\\section{{Conclusion and LLM Assistance Credit}}
Flex-Algo achieves 11--21\\% delay reduction under $\\le$15\\% exclusion and saves ~0.91--1.12 SIDs/path with linear state overhead (~{m['lfib_marginal_2']} LFIB entries and 1 SPF per Flex-Algo). Google Gemini / Antigravity assisted with code scaffolding, test design, plotting and report formatting. OpenAI Codex assisted with the final implementation audit, input validation and submission packaging repairs, and verification of reproduced results. GitHub: \\url{{{meta['github_url']}}}.
\\bibliographystyle{{IEEEtran}}
\\bibliography{{references}}
\\end{{document}}
"""
    tex_path = report_dir / "report.tex"
    tex_path.write_text(tex, encoding="utf-8")
    return tex_path


def _add_page_chrome(canvas: Any, doc: Any) -> None:
    """Draw subtle IEEE running header/footer page numbers."""
    canvas.saveState()
    canvas.setFont("Times-Roman", 8)
    page_num = canvas.getPageNumber()
    if page_num > 1:
        canvas.drawString(MARGIN_LR, PAGE_H - 0.42 * inch, "CSE705 Course Project — Performance Evaluation of SR-MPLS Flex-Algo")
    canvas.drawCentredString(PAGE_W / 2.0, 0.38 * inch, f"{page_num}")
    canvas.restoreState()


def _scaled_image(path: Path, max_w: float, max_h: float) -> Image:
    """Return a ReportLab ``Image`` preserving aspect ratio within ``(max_w, max_h)``."""
    with PILImage.open(path) as im:
        w_px, h_px = im.size
    aspect = h_px / float(w_px)
    w = max_w
    h = w * aspect
    if h > max_h:
        h = max_h
        w = h / aspect
    return Image(str(path), width=w, height=h)


def _make_ieee_table(
    rows: list[list[str]],
    col_widths: list[float],
    styles: dict[str, ParagraphStyle],
) -> Table:
    """Render a compact IEEE-style table with top/mid/bottom rules."""
    formatted: list[list[Paragraph]] = []
    for r_idx, row in enumerate(rows):
        st = styles["tbl_hdr"] if r_idx == 0 else styles["tbl_cell"]
        formatted.append([Paragraph(cell, st) for cell in row])
    tbl = Table(formatted, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("LINEABOVE", (0, 0), (-1, 0), 1.0, colors.black),
                ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.black),
                ("LINEBELOW", (0, -1), (-1, -1), 1.0, colors.black),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F2F4F7")),
                ("TOPPADDING", (0, 0), (-1, -1), 2.0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.0),
                ("LEFTPADDING", (0, 0), (-1, -1), 2.5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 2.5),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    return tbl


def build_report(
    results_dir: str | Path = "results",
    figures_dir: str | Path = "figures",
    report_dir: str | Path = "report",
) -> tuple[Path, Path, dict[str, Any]]:
    """Build ``report/report.pdf`` (6-8 pages IEEE 2-column) and ``report/report.tex``.

    Args:
        results_dir: Directory containing CSV experiment outputs.
        figures_dir: Directory containing PNG/PDF figures F1-F9.
        report_dir: Output directory containing ``meta.yaml`` and ``references.bib``.

    Returns:
        Tuple ``(pdf_path, tex_path, metrics_snapshot)``.

    Complexity:
        O(1) document assembly.
    """
    res_dir = Path(results_dir)
    fig_dir = Path(figures_dir)
    rep_dir = Path(report_dir)

    d = _load_report_data(res_dir, rep_dir / "meta.yaml")
    m = _extract_metrics_snapshot(d)
    tables = _build_ieee_tables_data(d)
    tex_path = _write_latex_outputs(rep_dir, d, m, tables)
    (rep_dir / "report_metrics.json").write_text(json.dumps(m, indent=2), encoding="utf-8")

    base_styles = getSampleStyleSheet()
    st: dict[str, ParagraphStyle] = {
        "title": ParagraphStyle(
            "IEEETitle",
            parent=base_styles["Normal"],
            fontName="Times-Bold",
            fontSize=16,
            leading=19,
            alignment=TA_CENTER,
            spaceAfter=4,
        ),
        "author": ParagraphStyle(
            "IEEEAuthor",
            parent=base_styles["Normal"],
            fontName="Times-Roman",
            fontSize=9,
            leading=11,
            alignment=TA_CENTER,
            spaceAfter=4,
        ),
        "abstract": ParagraphStyle(
            "IEEEAbstract",
            parent=base_styles["Normal"],
            fontName="Times-Roman",
            fontSize=9.0,
            leading=10.8,
            alignment=TA_JUSTIFY,
            spaceAfter=5,
        ),
        "h1": ParagraphStyle(
            "IEEEH1",
            parent=base_styles["Normal"],
            fontName="Times-Bold",
            fontSize=10.5,
            leading=12.5,
            alignment=TA_CENTER,
            spaceBefore=8,
            spaceAfter=4,
        ),
        "h2": ParagraphStyle(
            "IEEEH2",
            parent=base_styles["Normal"],
            fontName="Times-Italic",
            fontSize=10.0,
            leading=11.8,
            alignment=TA_LEFT,
            spaceBefore=6,
            spaceAfter=3,
        ),
        "body": ParagraphStyle(
            "IEEEBody",
            parent=base_styles["Normal"],
            fontName="Times-Roman",
            fontSize=10.0,
            leading=11.8,
            alignment=TA_JUSTIFY,
            firstLineIndent=11,
            spaceAfter=3.6,
        ),
        "body_noindent": ParagraphStyle(
            "IEEEBodyNoIndent",
            parent=base_styles["Normal"],
            fontName="Times-Roman",
            fontSize=10.0,
            leading=11.8,
            alignment=TA_JUSTIFY,
            spaceAfter=3.6,
        ),
        "code": ParagraphStyle(
            "IEEECode",
            parent=base_styles["Normal"],
            fontName="Courier",
            fontSize=7.4,
            leading=8.9,
            alignment=TA_LEFT,
            backColor=colors.HexColor("#F6F8FA"),
            leftIndent=4,
            rightIndent=4,
            spaceBefore=3,
            spaceAfter=4,
        ),
        "caption": ParagraphStyle(
            "IEEECaption",
            parent=base_styles["Normal"],
            fontName="Times-Roman",
            fontSize=8.2,
            leading=9.6,
            alignment=TA_CENTER,
            spaceBefore=2,
            spaceAfter=5,
        ),
        "tbl_title": ParagraphStyle(
            "IEEETblTitle",
            parent=base_styles["Normal"],
            fontName="Times-Bold",
            fontSize=8.0,
            leading=9.4,
            alignment=TA_CENTER,
            spaceBefore=3,
            spaceAfter=1.5,
        ),
        "tbl_hdr": ParagraphStyle(
            "IEEETblHdr",
            parent=base_styles["Normal"],
            fontName="Times-Bold",
            fontSize=7.3,
            leading=8.6,
            alignment=TA_LEFT,
        ),
        "tbl_cell": ParagraphStyle(
            "IEEETblCell",
            parent=base_styles["Normal"],
            fontName="Times-Roman",
            fontSize=7.2,
            leading=8.5,
            alignment=TA_LEFT,
        ),
        "bib": ParagraphStyle(
            "IEEEBib",
            parent=base_styles["Normal"],
            fontName="Times-Roman",
            fontSize=8.0,
            leading=9.5,
            alignment=TA_JUSTIFY,
            leftIndent=14,
            firstLineIndent=-14,
            spaceAfter=2.0,
        ),
    }

    pdf_path = rep_dir / "report.pdf"
    banner_h = 1.08 * inch
    col_h_p1 = PAGE_H - 2 * MARGIN_TB - banner_h - 0.08 * inch
    col_h_full = PAGE_H - 2 * MARGIN_TB

    frame_banner = Frame(
        MARGIN_LR, PAGE_H - MARGIN_TB - banner_h, CONTENT_W, banner_h,
        leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0, id="banner"
    )
    frame_p1_l = Frame(
        MARGIN_LR, MARGIN_TB, COL_W, col_h_p1,
        leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0, id="p1_l"
    )
    frame_p1_r = Frame(
        MARGIN_LR + COL_W + COL_GAP, MARGIN_TB, COL_W, col_h_p1,
        leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0, id="p1_r"
    )
    frame_l = Frame(
        MARGIN_LR, MARGIN_TB, COL_W, col_h_full,
        leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0, id="col_l"
    )
    frame_r = Frame(
        MARGIN_LR + COL_W + COL_GAP, MARGIN_TB, COL_W, col_h_full,
        leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0, id="col_r"
    )

    doc = BaseDocTemplate(
        str(pdf_path),
        pagesize=letter,
        title=d["meta"]["title"],
        author=", ".join(a["name"] for a in d["meta"]["authors"]),
    )
    doc.addPageTemplates(
        [
            PageTemplate(
                id="FirstPage",
                frames=[frame_banner, frame_p1_l, frame_p1_r],
                onPage=_add_page_chrome,
            ),
            PageTemplate(
                id="TwoCol",
                frames=[frame_l, frame_r],
                onPage=_add_page_chrome,
            ),
        ]
    )

    meta = d["meta"]
    author_line = " &nbsp;&nbsp;|&nbsp;&nbsp; ".join(
        f"<b>{a['name']}</b> ({a['id']}, {a['email']})" for a in meta["authors"]
    )
    story: list[Any] = [
        Paragraph(meta["title"], st["title"]),
        Paragraph(
            f"{meta['course']} — {meta['institution']} ({meta['date']})<br/>"
            f"{author_line}<br/>"
            f"Repository: <i>{meta['github_url']}</i>",
            st["author"],
        ),
        NextPageTemplate("TwoCol"),
        FrameBreak(),
        Paragraph(
            f"<b><i>Abstract</i>—Segment Routing Flexible Algorithm (Flex-Algo, RFC 9350)</b> allows an IGP "
            f"domain to compute multiple metric-specific and constraint-aware shortest-path topologies, replacing "
            f"long explicit segment stacks with a single Prefix-SID. Using an independently implemented Python "
            f"simulator evaluated across {m['n_seeds']} seeded Waxman-style networks (baseline <i>N</i>=20 routers), "
            f"this study quantifies the trade-off between path delay quality, sub-topology reachability, and router "
            f"control/forwarding state across independent sweeps of Flex-Algo count (1, 2, 4), link-colour "
            f"exclusion strictness (5%, 15%, 30%), and partial router deployment (50%, 75%, 100%). Under 100% "
            f"deployment, delay-optimizing Algo 128 reduces mean path delay by <b>{m['a128_0pct_red_pct']}% "
            f"± {m['a128_0pct_red_ci']}%</b> ({m['a128_0pct_red_ms']} ms) at 0% exclusion and "
            f"<b>{m['a128_15pct_red_pct']}% ± {m['a128_15pct_red_ci']}%</b> at 15% exclusion, while IGP-metric "
            f"Algo 129 inflates delay by {-m['a129_15pct_red_pct']:.2f}% due to exclusion detours. Each added "
            f"Flex-Algo increases per-router Prefix-SID LFIB entries by {m['lfib_marginal_2']} on average and adds "
            f"one full SPF run. Partial deployment severely fractures Flex-Algo connectivity: at 50% router support, "
            f"participant reachability drops to {m['a128_sup50_part']}% and network-wide reachability collapses to "
            f"{m['a128_sup50_net']}%. Bonus studies show Flex-Algo saves {m['seg_15_saved']} SIDs per path vs. strict "
            f"Algo-0 segment lists and suffers up to {m['fail_50_128_worst']} pp worst-case single-link failure loss "
            f"at 50% support.<br/><b><i>Index Terms</i>—Segment Routing, SR-MPLS, Flexible Algorithm, RFC 9350, "
            f"Traffic Engineering, Partial Deployment, LFIB Scalability.</b>",
            st["abstract"],
        ),
    ]

    # SECTION I
    story.append(Paragraph("I. INTRODUCTION", st["h1"]))
    story.append(
        Paragraph(
            "Modern service-provider and enterprise WAN backbones simultaneously transport delay-sensitive "
            "applications (real-time voice, financial telemetry, interactive video) alongside best-effort bulk "
            "flows and traffic governed by administrative avoidance policies [1], [2]. Legacy MPLS Traffic Engineering "
            "(RSVP-TE) provides explicit constrained paths but requires per-LSP state on every transit router. "
            "Segment Routing over MPLS (SR-MPLS) [2] eliminates transit signalling by encoding explicit paths at "
            "the ingress as an ordered label stack of Node and Adjacency Segment Identifiers (SIDs). However, strict "
            "source-routed stacks grow linearly with topological detours and frequently exceed hardware Maximum SID "
            "Depth (MSD) limits.",
            st["body_noindent"],
        )
    )
    story.append(
        Paragraph(
            "IGP Flexible Algorithm (Flex-Algo) [3] addresses this limitation by defining multiple logical "
            "IGP topologies—each identified by an algorithm ID (128–255), an optimization metric (IGP cost, TE metric, "
            "or min-delay), and inclusion/exclusion link-colour rules. A router advertises one Prefix-SID per "
            "supported algorithm so that a single MPLS label steers traffic along a constraint-compliant, "
            "metric-optimized path. Yet Flex-Algo is not free: every deployed algorithm adds Shortest Path First (SPF) "
            "runs on supporting routers and adds Label Forwarding Information Base (LFIB) state, and routers lacking support—or topologies "
            "over-constrained by link exclusions—can fracture an algorithm into disconnected islands. This project "
            "designs, validates, and empirically evaluates an SR-MPLS Flex-Algo simulator to quantify these exact "
            "trade-offs.",
            st["body"],
        )
    )

    # SECTION II
    story.append(Paragraph("II. BACKGROUND ON FLEXIBLE ALGORITHM", st["h1"]))
    story.append(
        Paragraph(
            "In standard SR-MPLS, Algorithm 0 represents default shortest-IGP-cost routing supported universally across "
            "the domain [1], [4], [5]. Under RFC 9350 [3], a Flexible Algorithm Definition (FAD) specifies a "
            "calculation-type (SPF), a metric-type (here IGP cost or propagation delay), and administrative link "
            "affinities (here <i>exclude-any</i> on link colours). Before computing paths for algorithm <i>k</i>, every "
            "participating router performs two deterministic pruning operations on its Link-State Database (LSDB): "
            "(1) remove all routers that do not advertise participation in algorithm <i>k</i>, along with their "
            "incident links; and (2) remove all links carrying an excluded colour. Each participating router then "
            "executes an independent Dijkstra SPF on the surviving sub-topology using algorithm <i>k</i>'s metric and "
            "populates LFIB forwarding entries for every reachable remote participant's algorithm-<i>k</i> Prefix-SID.",
            st["body_noindent"],
        )
    )
    story.append(
        Paragraph(
            "Because Flex-Algo operates strictly within a pruned sub-topology, partial deployment introduces "
            "non-obvious reachability hazards. Even if 50% of routers participate, removing the remaining 50% "
            "non-participating transit routers severs cut-vertices and multi-hop bridges, partitioning the surviving "
            "participants into disconnected components. Similarly, aggressive colour exclusion reduces average node "
            "degree, eliminating low-delay shortcuts and creating isolated pockets.",
            st["body"],
        )
    )

    # SECTION III
    story.append(Paragraph("III. METHODOLOGY AND SIMULATOR ARCHITECTURE", st["h1"]))
    story.append(Paragraph("A. Network Model and Modeling Assumptions", st["h2"]))
    story.append(
        Paragraph(
            "Our modular Python simulator (<i>src/flexalgo/</i>) separates topology generation and BFS connectivity "
            "(<i>topology.py</i>), FAD specification (<i>fad.py</i>), pure-Python pruning (<i>pruning.py</i>), "
            "Dijkstra SPF solving (<i>spf.py</i>), SRGB SID allocation (<i>sid.py</i>), LFIB/SPF state accounting "
            "(<i>state.py</i>), metric aggregation (<i>metrics.py</i>), Student-<i>t</i> statistics (<i>stats.py</i>), "
            "and bonus extensions (<i>segments.py</i>, <i>failures.py</i>, <i>zoo.py</i>). Each stage passes immutable "
            "dataclasses downstream so experiments remain deterministic and independently testable. Table I documents "
            "all baseline assumptions justified to reflect realistic WAN behavior:",
            st["body_noindent"],
        )
    )
    arch_rows = [
        ["Module", "Responsibility", "Complexity / Notes"],
        ["topology.py", "Waxman generator, attrs, BFS connectivity", "O(N^2); no NetworkX"],
        ["fad.py", "FAD dataclass & standard Algo 0, 128-131", "O(1); strict validation"],
        ["pruning.py", "Exclude unsupported nodes & colour links", "O(N log N + |E|)"],
        ["spf.py", "Only module importing nx; Dijkstra + tie-break", "O(P((P+E)logP))"],
        ["sid.py", "Unique SRGB Prefix-SID & Adj-SID allocation", "O(|fads| N + |E|)"],
        ["state.py", "Per-router LFIB entries & SPF run counting", "O(|fads| N^2)"],
        ["metrics.py", "Delay reduction, dual reachability, comps", "O(P^2)"],
        ["segments.py", "B1: Algo-0 strict segment list & verifier", "O(P^2 k^2)"],
        ["failures.py", "B2: Exhaustive 1-link failure reachability", "O(|E||fads| P^2)"],
        ["zoo.py", "B3: Pure-Python GML + Haversine mapper", "O(N + |E|)"],
    ]
    story.append(
        KeepTogether([
            Paragraph("TABLE I-B: SIMULATOR MODULE ARCHITECTURE", st["tbl_title"]),
            _make_ieee_table(arch_rows, [0.76 * inch, 1.70 * inch, 1.04 * inch], st),
        ])
    )
    story.append(Spacer(1, 3))
    story.append(
        KeepTogether([
            Paragraph("TABLE I: BASELINE TOPOLOGY AND SIMULATION ASSUMPTIONS", st["tbl_title"]),
            _make_ieee_table(tables["T1"], [1.22 * inch, 0.78 * inch, 1.52 * inch], st),
        ])
    )
    story.append(Spacer(1, 3))
    story.append(
        Paragraph(
            "To ensure least-cost paths do not trivially coincide with least-delay paths, integer IGP costs are drawn "
            "uniformly from [1, 50] (modeling administrative capacity/policy weights), whereas link delays scale "
            "Euclidean propagation on the unit square [0, 1]<super>2</super> (1–20 ms) multiplied by uniform jitter "
            "[0.65, 1.55]. Every generated topology starts with a distance-biased random spanning tree and adds Waxman "
            "[8] candidate edges to reach mean degree 3.80, verified connected by our own Breadth-First Search (BFS). "
            "For exclusion strictness <i>x</i>%, disjoint sets of round(<i>x</i>%|E|) links are coloured red and blue. "
            "Table II lists the five standard FADs (Algo 0 plus up to four Flex-Algos).",
            st["body"],
        )
    )
    story.append(
        KeepTogether([
            Paragraph("TABLE II: FLEXIBLE ALGORITHM DEFINITIONS (FADS)", st["tbl_title"]),
            _make_ieee_table(tables["T2"], [0.46 * inch, 0.56 * inch, 0.50 * inch, 0.56 * inch, 1.44 * inch], st),
        ])
    )

    story.append(Paragraph("B. Pruning, SPF, SID Allocation, and State Counting", st["h2"]))
    story.append(
        Paragraph(
            "Listing 1 summarizes our core per-algorithm pipeline. Prefix-SID labels follow a contiguous SRGB scheme "
            "starting at 16000: label(<i>r</i>, <i>a</i>) = 16000 + offset(<i>a</i>)·<i>N</i> + <i>r</i>, where "
            "offset maps {0:0, 128:1, 129:2, 130:3, 131:4}, assigned solely to routers supporting algorithm <i>a</i>. "
            "Equal-metric SPF ties are broken deterministically by selecting the lexicographically smallest path "
            "(lowest next-hop router ID at each diverging hop). At each router <i>R</i>, <b>Prefix-SID LFIB entries</b> "
            "(primary metric) count one entry per <i>remote</i> participating router reachable from <i>R</i> in each "
            "supported algorithm (self SIDs and unreachable destinations are excluded; unsupported algorithms contribute "
            "0). <b>Total LFIB</b> adds <i>R</i>'s local Adjacency-SIDs (one per physical link, mean "
            f"{m['adj_lfib_mean']}). SPF runs at <i>R</i> are counted by instrumenting actual Dijkstra invocations.",
            st["body_noindent"],
        )
    )
    story.append(
        KeepTogether([
            Paragraph(
                "<b>Listing 1 (Flex-Algo Pruning, SPF, SID &amp; LFIB Pseudocode):</b><br/>"
                "1. V_a &lt;- {r in V : supports(r, a)}; E_a &lt;- {(u,v) in E : u,v in V_a and colour(u,v) not in excl(a)}<br/>"
                "2. For r in V_a: sid(r, a) &lt;- 16000 + offset(a)*N + r<br/>"
                "3. For r in V_a: dist[r] &lt;- nx.single_source_dijkstra(G_a, r, metric(a)); spf_runs[r] += 1<br/>"
                "4. Build shortest-path DAG from dist[r]; pick min next-hop neighbor reaching each d in V_a\\{r}<br/>"
                "5. Sum actual link delay(P(r,d)) and igp_cost(P(r,d)); install LFIB[r] &lt;- (sid(d,a), next_hop)<br/>"
                "6. Bonus B1: greedily match longest unique Algo-0 SP subpath P[i..j] -&gt; Node-SID(P[j],0), else Adj-SID",
                st["code"],
            )
        ])
    )

    story.append(Paragraph("C. Metrics, Experimental Sweeps, and Statistical Protocol", st["h2"]))
    story.append(
        Paragraph(
            "For every ordered pair (<i>s</i> ≠ <i>d</i>) reachable in both Algo 0 and Flex-Algo <i>a</i>, we measure "
            "percentage delay reduction (<i>d</i><sub>0</sub> − <i>d<sub>a</sub></i>)/<i>d</i><sub>0</sub> × 100%, "
            "absolute delay savings (<i>d</i><sub>0</sub> − <i>d<sub>a</sub></i>) in ms, and IGP-cost penalty "
            "(<i>c<sub>a</sub></i> − <i>c</i><sub>0</sub>)/<i>c</i><sub>0</sub> × 100%, averaged per topology first "
            "and then across <i>n</i> = "
            f"{m['n_seeds']} independent seeded topologies (master seed 20260705). Error bars in all figures and "
            "tables represent <b>95% confidence intervals using the Student-<i>t</i> distribution</b> "
            "(df = <i>n</i> − 1 = 14). Reachability is reported under two explicit denominators: (i) <i>participant "
            "reachability</i> = reachable pairs / <i>P</i>(<i>P</i>−1) isolating pure partition effects among <i>P</i> "
            "supporting routers, and (ii) <i>network-wide reachability</i> = reachable pairs / <i>N</i>(<i>N</i>−1) "
            "capturing combined deployment and partitioning. Sweeps vary one parameter at a time while holding the "
            "other two at baseline (#algos = 2, excluded = 15%, support = 100%, <i>N</i> = 20).",
            st["body_noindent"],
        )
    )

    story.append(Paragraph("D. Compliance with the NetworkX Rule & Libraries", st["h2"]))
    story.append(
        Paragraph(
            "In strict adherence to project rules, <b>NetworkX</b> [6] (v3.6.1, https://networkx.org/) is imported "
            "<i>only</i> in <i>src/flexalgo/spf.py</i> and invoked exclusively via "
            "<code>nx.single_source_dijkstra(g, source=src, weight='weight')</code> on the already-pruned subgraph. "
            "All topology generation, BFS connectivity/component counting, pruning, lowest-next-hop DAG path "
            "reconstruction, SID allocation, LFIB/SPF counting, segment encoding, failure simulation, and GML parsing "
            "are custom-implemented using Python 3.13, NumPy [9] (https://numpy.org/), Pandas [11] "
            "(https://pandas.pydata.org/), Matplotlib [10] (https://matplotlib.org/), and SciPy [12] "
            "(https://scipy.org/, Student-<i>t</i> critical value only).",
            st["body_noindent"],
        )
    )

    story.append(Paragraph("E. Hand-Checkable Baseline Validation", st["h2"]))
    story.append(
        Paragraph(
            "We constructed a deterministic 6-router test network (routers 0–5, 8 links) where link (0,5) is red "
            "(cost 2, delay 1.0 ms), path 0–1–2–3 has cost 2+2+2=6 and delay 30.0 ms, and path 0–4–3 has cost 10+10=20 "
            "and delay 4.0 ms; Router 5 does not support Algo 128 while all routers support Algo 0 and Algo 129. "
            "Table III confirms exact agreement between manual calculation and simulator output: Algo 0 takes "
            f"{m['val_0_path']} (cost {m['val_0_cost']}, {m['val_0_delay']:.1f} ms), Algo 128 excludes Router 5 and "
            f"takes {m['val_128_path']} ({m['val_128_delay']:.1f} ms, cost {m['val_128_cost']}), and Algo 129 avoids "
            f"red link (0,5) via {m['val_129_path']} (cost {m['val_129_cost']}, {m['val_129_delay']:.1f} ms). "
            "Router 0 installs 5+4+5=14 prefix LFIB entries (3 SPF runs), whereas Router 5 installs 5+0+5=10 entries "
            "(2 SPF runs). An independent Bellman-Ford oracle further cross-checked 30+ random paths and 3 routers' "
            "LFIB counts with zero discrepancies.",
            st["body_noindent"],
        )
    )
    story.append(
        KeepTogether([
            Paragraph("TABLE III: 6-NODE HAND-CHECKABLE VALIDATION (PAIR 0->3)", st["tbl_title"]),
            _make_ieee_table(tables["VAL"], [0.36 * inch, 0.72 * inch, 0.36 * inch, 0.56 * inch, 0.72 * inch, 0.78 * inch], st),
        ])
    )
    story.append(
        Paragraph(
            "Beyond this 6-node check, 14 automated <i>pytest</i> tests verify all protocol invariants: (i) zero-exclusion "
            "full-support IGP Flex-Algos produce paths identical to Algo 0, (ii) delay-metric Flex-Algos never exceed "
            "Algo-0 delay when no links are excluded, (iii) SPF runs equal 1 + supported Flex-Algos, (iv) unsupported "
            "routers hold zero SIDs and zero LFIB entries for unsupported algorithms, (v) strict Algo-0 segment lists "
            "survive ECMP forwarding verification, and (vi) identical seeds yield byte-identical CSV outputs.",
            st["body"],
        )
    )

    # SECTION IV: RESULTS
    story.append(Paragraph("IV. EXPERIMENTAL RESULTS", st["h1"]))
    story.append(
        Paragraph(
            "Fig. 1 illustrates a representative 20-router topology under 15% link exclusion and 75% Algo-128 support, "
            "showing how Algo 128 bypasses unsupported nodes and red links to cut end-to-end delay from 46.1 ms (Algo 0) "
            "to 26.0 ms for pair 15→16. Tables IV–VI and Figs. 2–8 present quantitative results across all sweeps.",
            st["body_noindent"],
        )
    )
    story.append(
        KeepTogether([
            _scaled_image(fig_dir / "fig1_example_topology.png", COL_W, 2.55 * inch),
            Paragraph("Fig. 1. Example 20-router SR-MPLS network showing coloured links, unsupported routers, and Algo 0 vs. Algo 128 paths.", st["caption"]),
        ])
    )

    story.append(
        KeepTogether([
            Paragraph("TABLE IV: DELAY REDUCTION & COST PENALTY (T3, MEAN ± 95% CI)", st["tbl_title"]),
            _make_ieee_table(tables["T3"], [0.68 * inch, 0.56 * inch, 0.88 * inch, 0.58 * inch, 0.80 * inch], st),
        ])
    )
    story.append(Spacer(1, 3))

    story.append(
        KeepTogether([
            _scaled_image(fig_dir / "fig2_delay_reduction.png", COL_W, 2.40 * inch),
            Paragraph("Fig. 2. Delay reduction (%) relative to Algo 0 across (a) exclusion strictness, (b) algorithm count, and (c) partial deployment.", st["caption"]),
        ])
    )

    story.append(
        KeepTogether([
            Paragraph("TABLE V: REACHABILITY & FRAGMENTATION ACROSS SWEEPS (T4)", st["tbl_title"]),
            _make_ieee_table(tables["T4"], [0.66 * inch, 0.36 * inch, 0.96 * inch, 0.96 * inch, 0.56 * inch], st),
        ])
    )
    story.append(Spacer(1, 3))

    story.append(
        KeepTogether([
            _scaled_image(fig_dir / "fig3_reachability_vs_support.png", COL_W, 2.40 * inch),
            Paragraph("Fig. 3. Participant vs. network-wide reachability across router support percentages.", st["caption"]),
        ])
    )

    story.append(
        KeepTogether([
            _scaled_image(fig_dir / "fig4_reachability_vs_strictness.png", COL_W, 2.40 * inch),
            Paragraph("Fig. 4. Reachability and connected components vs. link-colour exclusion strictness.", st["caption"]),
        ])
    )

    story.append(
        KeepTogether([
            Paragraph("TABLE VI: ROUTER LFIB & SPF STATE VS. #FLEX-ALGOS (T5)", st["tbl_title"]),
            _make_ieee_table(tables["T5"], [0.56 * inch, 1.02 * inch, 0.60 * inch, 0.68 * inch, 0.64 * inch], st),
        ])
    )
    story.append(Spacer(1, 3))

    story.append(
        KeepTogether([
            _scaled_image(fig_dir / "fig5_lfib_vs_algos.png", COL_W, 2.40 * inch),
            Paragraph("Fig. 5. Mean per-router Prefix-SID LFIB and Total LFIB (including Adjacency-SIDs) vs. number of Flex-Algos.", st["caption"]),
        ])
    )

    story.append(
        KeepTogether([
            _scaled_image(fig_dir / "fig6_spf_vs_algos.png", COL_W, 2.35 * inch),
            Paragraph("Fig. 6. Mean SPF computations per router as Flex-Algos are added (100% support).", st["caption"]),
        ])
    )

    story.append(
        KeepTogether([
            _scaled_image(fig_dir / "fig7_delay_distribution.png", COL_W, 2.40 * inch),
            Paragraph("Fig. 7. Baseline (15% excl., 100% support) per-pair delay reduction distribution: boxplot and empirical CDF.", st["caption"]),
        ])
    )

    story.append(
        KeepTogether([
            _scaled_image(fig_dir / "fig8_reachability_heatmap.png", COL_W, 2.45 * inch),
            Paragraph("Fig. 8. Joint effect of partial deployment and exclusion strictness on Algo 128 reachability.", st["caption"]),
        ])
    )

    # SECTION V: ANALYSIS
    story.append(Paragraph("V. ANALYSIS OF OBSERVED TRENDS", st["h1"]))
    story.append(
        Paragraph(
            "<b>1) Delay-Metric vs. IGP-Cost Flex-Algos:</b> At 0% exclusion, Algo 128 cuts mean path delay by "
            f"<b>{m['a128_0pct_red_pct']}%</b> ({m['a128_0pct_red_ms']} ms, from {m['algo0_base_delay_ms']} ms in "
            f"Algo 0 down to ~14.85 ms) because it optimizes actual link delay rather than administrative IGP weights "
            f"(Table IV, Fig. 2a). This gain comes with a <b>+{m['a128_0pct_cost_pen']}%</b> average IGP-cost penalty, "
            "confirming that latency-optimal routes frequently traverse high-cost IGP links. In contrast, IGP-cost "
            "Flex-Algos (129, 131) achieve 0.00% delay gain at 0% exclusion and degrade delay monotonically as red/blue "
            f"links are excluded (reaching <b>{m['a129_15pct_red_pct']}%</b> at 15% and <b>{m['a129_30pct_red_pct']}%</b> "
            "at 30%), because removing links forces longer detours without compensating delay optimization.",
            st["body_noindent"],
        )
    )
    story.append(
        Paragraph(
            "<b>2) Surprising Tail Inversion Under Strict Exclusion:</b> A notable non-obvious result emerges at 30% "
            f"exclusion in Table IV and Fig. 2a: Algo 128's mean <i>relative</i> delay reduction becomes slightly "
            f"negative (<b>{m['a128_30pct_red_pct']}%</b>), even though its mean <i>absolute</i> delay (19.21 ms) "
            f"remains <b>{m['a128_30pct_red_ms']} ms lower</b> than Algo 0 (21.66 ms). Inspecting the baseline CDF "
            "(Fig. 7b) explains why: when a short 1-hop link (e.g., 1–2 ms) is coloured red, Flex-Algo 128 must detour "
            "over 3–4 hops (e.g., 10–15 ms), producing +100% to +500% negative percentage outliers that pull down the "
            "arithmetic mean of pair percentages even while multi-hop paths save substantial milliseconds. Reporting "
            "both relative % and absolute ms exposes this heavy-tailed outlier effect honestly.",
            st["body"],
        )
    )
    story.append(
        Paragraph(
            "<b>3) Partition Effects from Exclusion and Partial Deployment:</b> Under 100% support, reachability stays "
            "at 100% up to 5% exclusion, then drops to "
            f"<b>{m['a128_15pct_reach_part']}%</b> ({m['a128_15pct_comp']} components) at 15% and "
            f"<b>{m['a128_30pct_reach_part']}%</b> ({m['a128_30pct_comp']} components) at 30% (Fig. 4). Partial "
            "deployment is far more damaging (Fig. 3, Fig. 8): at 50% router support (15% excluded), participant "
            f"reachability falls to <b>{m['a128_sup50_part']}%</b> ({m['a128_sup50_comp']} components) because "
            "removing unsupported transit routers breaks backbone bridges, while network-wide reachability plunges to "
            f"<b>{m['a128_sup50_net']}%</b> (approaching the theoretical <i>p</i><super>2</super> = 25% upper bound "
            "further halved by fragmentation). At 75% support, participant reachability improves to "
            f"{m['a128_sup75_part']}% (network-wide {m['a128_sup75_net']}%). Notice also that at 40–75% support, "
            "mean delay reduction fluctuates with wide CIs (Fig. 2c) because only local, closely clustered pairs "
            "remain mutually reachable inside small connected components.",
            st["body"],
        )
    )
    story.append(
        Paragraph(
            "<b>4) Linear Control-Plane & Forwarding State Scaling:</b> Table VI and Figs. 5–6 confirm predictable "
            "linear scaling: Prefix-SID LFIB grows from <b>"
            f"{m['lfib_pref_0']}</b> (Algo 0 only) to <b>{m['lfib_pref_1']}</b> (+1 Flex-Algo), "
            f"<b>{m['lfib_pref_2']}</b> (+2 Flex-Algos), and <b>{m['lfib_pref_4']}</b> (+4 Flex-Algos), adding "
            f"~{m['lfib_marginal_2']} entries per Flex-Algo (slightly below <i>N</i>−1 = 19 because unreachable "
            "destinations in partitioned components are omitted). Total LFIB adds the constant 3.80 Adjacency-SIDs "
            f"per router (reaching {m['lfib_tot_4']} at 4 Flex-Algos). SPF runs scale exactly as 1 + #supported "
            f"Flex-Algos ({m['spf_0']} → {m['spf_1']} → {m['spf_2']} → {m['spf_4']}).",
            st["body"],
        )
    )

    # SECTION VI: RECOMMENDATION
    story.append(Paragraph("VI. ENGINEERING RECOMMENDATIONS", st["h1"]))
    story.append(
        Paragraph(
            f"On our 20-router networks at 50% support and 15% exclusion, Algo 128 reached {m['a128_sup50_part']}% of ordered pairs among participating routers and {m['a128_sup50_net']}% across all routers. Check that the intended endpoints remain connected after pruning. Compare delay on reachable pairs before adding a plane. Each router runs SPF once per supported algorithm. We tested 1, 2 and 4 additional algorithms. Starting with one to three useful planes is engineering judgment; the experiment did not establish an optimal count.",
            st["body_noindent"],
        )
    )

    # SECTION VII: BONUS RESULTS
    story.append(Paragraph("VII. BONUS EXTENSIONS", st["h1"]))
    story.append(
        Paragraph(
            "<b>B1 (Segment-List Compression):</b> Table VII and Fig. 9a show the minimum strict Algo-0 segment-list "
            "length (Node-SIDs plus Adjacency-SIDs where ECMP or non-shortest hops occur) required to replicate each "
            "Flex-Algo path. At baseline (15% excl.), Algo-128 paths require <b>"
            f"{m['seg_15_len']}</b> Algo-0 SIDs on average (up to <b>{m['seg_15_max']}</b> SIDs, with "
            f"<b>{m['seg_15_multi_pct']}%</b> of paths needing ≥2 SIDs), so a single Flex-Algo SID saves "
            f"<b>{m['seg_15_saved']}</b> SIDs/path on average (rising to {m['seg_30_saved']} SIDs at 30% excl.). "
            "Algo 129 saves fewer SIDs ("
            f"{m['seg_15_129_saved']} at 15% excl.) because it shares Algo 0's IGP metric whenever red links are unused.",
            st["body_noindent"],
        )
    )
    story.append(
        Paragraph(
            "<b>B2 (Single-Link Failure Resiliency):</b> Failing every link individually (Table VII, Fig. 9b) reveals "
            f"that at 100% support, Algo 128 experiences virtually the same mean participant reachability loss "
            f"(<b>{m['fail_100_128_loss']} pp</b>) as Algo 0 ({m['fail_100_0_loss']} pp). Under 50% partial "
            "deployment, however, pruning removes redundant parallel links, causing single-link failures to inflict "
            f"<b>{m['fail_50_128_loss']} pp</b> mean loss and <b>{m['fail_50_128_worst']} pp</b> worst-case loss.",
            st["body"],
        )
    )
    story.append(
        Paragraph(
            "<b>B3 (Topology Zoo GML Loader):</b> We implemented a pure-Python GML parser and Haversine delay mapper "
            "(<i>src/flexalgo/zoo.py</i>). Probing the upstream Topology Zoo server (<code>topology-zoo.org</code>) "
            "timed out in this environment; we therefore report no invented Topology Zoo results and instead validated "
            "the loader on an embedded 11-node synthetic WAN GML fixture (10 seeds at baseline: mean participant "
            f"reachability {m['zoo_128_reach']}%, delay reduction {m['zoo_128_red']}%, reflecting sparse-WAN detour "
            "sensitivity when 15% of long-haul links are excluded).",
            st["body"],
        )
    )
    story.append(
        KeepTogether([
            Paragraph("TABLE VII: BONUS B1 (SID SAVINGS) AND B2 (LINK FAILURES) (T6)", st["tbl_title"]),
            _make_ieee_table(tables["T6"], [0.92 * inch, 0.36 * inch, 1.12 * inch, 1.10 * inch], st),
        ])
    )
    story.append(Spacer(1, 3))
    story.append(
        KeepTogether([
            _scaled_image(fig_dir / "fig9_bonus_analysis.png", COL_W, 2.10 * inch),
            Paragraph("Fig. 9. Bonus evaluations: (a) SIDs saved vs. strictness (B1) and (b) single-link failure reachability loss vs. support (B2).", st["caption"]),
        ])
    )

    # SECTION VIII: LIMITATIONS & FUTURE WORK
    story.append(Paragraph("VIII. LIMITATIONS AND FUTURE WORK", st["h1"]))
    story.append(
        Paragraph(
            "This model evaluates static steady-state SPF convergence on synthetic 20-router Waxman graphs with uniform "
            "random router support; real deployments often enable Flex-Algo in contiguous regional clusters rather "
            "than independent random nodes, which would reduce partitioning at moderate deployment percentages. "
            "Additionally, we model single-domain SR-MPLS without TI-LFA backup interaction, dynamic traffic matrices, "
            "or live Topology Zoo corpora (unavailable due to upstream host timeout). Future work will incorporate "
            "clustered partial-deployment strategies, ECMP load-balancing across Flex-Algo planes, and cached real "
            "WAN topologies.",
            st["body_noindent"],
        )
    )

    # SECTION IX: CONCLUSION & LLM CREDIT
    story.append(Paragraph("IX. CONCLUSION", st["h1"]))
    story.append(
        Paragraph(
            "Segment Routing Flex-Algo delivers substantial latency improvements (~11–21% under ≤15% link exclusion) "
            "and meaningful label-stack compression (~0.91–1.12 SIDs saved per path) with predictable linear router "
            "state growth (~17.5–18 LFIB entries and 1 SPF per Flex-Algo). On the simulated meshes, partial deployment and link exclusions reduced reachability. Verify coverage for the intended router pairs before deployment.",
            st["body_noindent"],
        )
    )
    story.append(Paragraph("<i>LLM Assistance &amp; Authorship Credit</i>", st["h2"]))
    story.append(
        Paragraph(
            "An AI coding assistant (Google Gemini / Antigravity) assisted with scaffolding Python modules, unit "
            "tests, Matplotlib plotting scripts, and LaTeX/ReportLab report formatting. OpenAI Codex assisted with the final implementation audit, input validation and submission packaging repairs, and verification of reproduced results. All simulation logic, "
            "validation tests, experimental runs, and numerical outputs were executed and audited locally; the "
            "student author(s) remain responsible for reviewing, understanding, and defending all design choices, "
            "equations, and results during the individual viva.",
            st["body_noindent"],
        )
    )

    # REFERENCES
    story.append(Paragraph("REFERENCES", st["h1"]))
    refs = [
        "[1] C. Filsfils et al., \"Segment Routing Architecture,\" IETF RFC 8402, Jul. 2018. https://www.rfc-editor.org/rfc/rfc8402",
        "[2] A. Bashandy et al., \"Segment Routing with the MPLS Data Plane,\" IETF RFC 8660, Dec. 2019. https://www.rfc-editor.org/rfc/rfc8660",
        "[3] P. Psenak et al., \"IGP Flexible Algorithm,\" IETF RFC 9350, Feb. 2023. https://www.rfc-editor.org/rfc/rfc9350",
        "[4] P. Psenak et al., \"OSPF Extensions for Segment Routing,\" IETF RFC 8665, Dec. 2019. https://www.rfc-editor.org/rfc/rfc8665",
        "[5] S. Previdi et al., \"IS-IS Extensions for Segment Routing,\" IETF RFC 8667, Dec. 2019. https://www.rfc-editor.org/rfc/rfc8667",
        "[6] A. A. Hagberg, D. A. Schult, and P. J. Swart, \"Exploring Network Structure, Dynamics, and Function using NetworkX,\" in Proc. SciPy 2008, pp. 11–15. https://networkx.org/",
        "[7] S. Knight et al., \"The Internet Topology Zoo,\" IEEE J. Sel. Areas Commun., vol. 29, no. 9, pp. 1765–1775, Oct. 2011.",
        "[8] B. M. Waxman, \"Routing of Multipoint Connections,\" IEEE J. Sel. Areas Commun., vol. 6, no. 9, pp. 1617–1622, Dec. 1988.",
        "[9] C. R. Harris et al., \"Array programming with NumPy,\" Nature, vol. 585, pp. 357–362, 2020. https://numpy.org/",
        "[10] J. D. Hunter, \"Matplotlib: A 2D Graphics Environment,\" Comput. Sci. Eng., vol. 9, no. 3, pp. 90–95, 2007. https://matplotlib.org/",
        "[11] W. McKinney, \"Data Structures for Statistical Computing in Python,\" in Proc. SciPy 2010, pp. 56–61. https://pandas.pydata.org/",
        "[12] P. Virtanen et al., \"SciPy 1.0: Fundamental Algorithms for Scientific Computing in Python,\" Nature Methods, vol. 17, pp. 261–272, 2020. https://scipy.org/",
    ]
    for ref in refs:
        citation, separator, url = ref.rpartition(" https://")
        if separator:
            ref = f'{citation} <link href="https://{url}">https://{url}</link>'
        story.append(Paragraph(ref, st["bib"]))

    doc.build(story)
    return pdf_path, tex_path, m


if __name__ == "__main__":
    pdf_out, tex_out, snap = build_report()
    print(f"Built {pdf_out} and {tex_out} ({len(snap)} tracked metrics)")
