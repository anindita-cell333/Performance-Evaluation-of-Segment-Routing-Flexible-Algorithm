"""Single-entry reproduction pipeline: tests -> experiments -> figures -> report -> slides -> checks."""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import fitz
import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from flexalgo.experiments import run_all_experiments  # noqa: E402
from flexalgo.plotting import generate_all_figures  # noqa: E402


def _run_step(cmd: list[str], label: str) -> None:
    """Run a subprocess step and fail fast on non-zero exit."""
    print(f"\n[STEP] {label}: {' '.join(cmd)}")
    proc = subprocess.run(cmd, cwd=ROOT_DIR, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"{label} failed with exit code {proc.returncode}")


def verify_compliance_and_outputs() -> None:
    """Automated consistency audit over code, CSVs, figures, report PDF, and slides."""
    print("\n[CHECK] Running automated compliance & consistency checks...")

    # 1. NetworkX imported ONLY in src/flexalgo/spf.py
    nx_importers: list[str] = []
    for py_file in sorted((ROOT_DIR / "src").rglob("*.py")) + sorted((ROOT_DIR / "tests").rglob("*.py")):
        text = py_file.read_text(encoding="utf-8")
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("#"):
                continue
            if "import networkx" in stripped or "from networkx" in stripped:
                nx_importers.append(str(py_file.relative_to(ROOT_DIR)))
    assert nx_importers == [str(Path("src/flexalgo/spf.py"))], (
        f"NetworkX must only be imported in src/flexalgo/spf.py, found: {nx_importers}"
    )

    # 2. Check all CSVs for NaN/Inf, >= 10 seeds, sweep independence, and pair denominator invariants
    res_dir = ROOT_DIR / "results"
    for csv_path in sorted(res_dir.glob("*.csv")):
        df = pd.read_csv(csv_path)
        num_df = df.select_dtypes(include=[np.number])
        assert not num_df.isna().any().any(), f"NaN in {csv_path.name}"
        assert np.all(np.isfinite(num_df.to_numpy(dtype=float))), f"Inf in {csv_path.name}"

    s1 = pd.read_csv(res_dir / "summary_sweep_num_algos.csv")
    assert s1["excluded_pct"].nunique() == 1 and s1["support_pct"].nunique() == 1
    assert set(s1["num_flex_algos"].unique()) >= {1, 2, 4}
    assert (s1["n_seeds"] >= 10).all()

    s2 = pd.read_csv(res_dir / "summary_sweep_strictness.csv")
    assert s2["num_flex_algos"].nunique() == 1 and s2["support_pct"].nunique() == 1
    assert {round(x, 2) for x in s2["excluded_pct"].unique()} >= {0.05, 0.15, 0.30}
    assert (s2["n_seeds"] >= 10).all()

    s3 = pd.read_csv(res_dir / "summary_sweep_support.csv")
    assert s3["num_flex_algos"].nunique() == 1 and s3["excluded_pct"].nunique() == 1
    assert {round(x, 2) for x in s3["support_pct"].unique()} >= {0.50, 0.75, 1.00}
    assert (s3["n_seeds"] >= 10).all()

    for raw_name in ("raw_sweep_num_algos.csv", "raw_sweep_strictness.csv", "raw_sweep_support.csv"):
        rdf = pd.read_csv(res_dir / raw_name)
        assert (rdf["reachable_pairs"] <= rdf["participant_pairs"]).all(), f"Reach > P(P-1) in {raw_name}"
        assert (rdf["reachable_pairs"] <= rdf["total_network_pairs"]).all(), f"Reach > N(N-1) in {raw_name}"

    # 3. Check all figures exist as PNG & PDF
    fig_dir = ROOT_DIR / "figures"
    expected_figs = [
        "fig1_example_topology",
        "fig2_delay_reduction",
        "fig3_reachability_vs_support",
        "fig4_reachability_vs_strictness",
        "fig5_lfib_vs_algos",
        "fig6_spf_vs_algos",
        "fig7_delay_distribution",
        "fig8_reachability_heatmap",
        "fig9_bonus_analysis",
    ]
    for stem in expected_figs:
        assert (fig_dir / f"{stem}.png").exists(), f"Missing {stem}.png"
        assert (fig_dir / f"{stem}.pdf").exists(), f"Missing {stem}.pdf"

    # 4. Check PDF page count (6-8 pages), no TODO/FIXME/"??", and CSV-metric consistency
    rep_pdf = ROOT_DIR / "report" / "report.pdf"
    assert rep_pdf.exists(), "Missing report/report.pdf"
    doc = fitz.open(rep_pdf)
    page_count = len(doc)
    assert 6 <= page_count <= 8, f"Report page count must be 6-8, got {page_count}"
    full_text = "\n".join(page.get_text() for page in doc)
    doc.close()

    for forbidden in ("TODO", "FIXME", "lorem ipsum", "??"):
        assert forbidden not in full_text, f"Forbidden token {forbidden!r} found in report.pdf"

    metrics_snap = json.loads((ROOT_DIR / "report" / "report_metrics.json").read_text(encoding="utf-8"))
    for key in ("a128_0pct_red_pct", "a128_15pct_red_pct", "a128_sup50_part", "a128_sup50_net", "lfib_pref_2"):
        val_str = str(metrics_snap[key])
        assert val_str in full_text, f"Metric {key}={val_str} missing from rendered report.pdf"

    # 5. Check slides open cleanly
    from pptx import Presentation

    prs = Presentation(str(ROOT_DIR / "slides" / "presentation.pptx"))
    assert 10 <= len(prs.slides) <= 14, f"Expected 10-14 slides, got {len(prs.slides)}"

    print(
        f"[CHECK] ALL AUTOMATED VERIFICATIONS PASSED "
        f"(PDF={page_count} pages, Slides={len(prs.slides)}, Figs=9 PNG+PDF)"
    )


def main() -> None:
    """Execute full end-to-end project build and verification."""
    t_start = time.time()

    _run_step(
        [sys.executable, "-m", "pytest", "-v", "--cov=src/flexalgo", "--cov-report=term-missing", "--cov-fail-under=85"],
        "Unit tests + coverage (>= 85%)",
    )
    _run_step(
        [
            sys.executable,
            "-m",
            "ruff",
            "check",
            "src",
            "tests",
            "run_all.py",
            "demo.py",
            "report/build_report.py",
            "slides/build_slides.py",
        ],
        "Ruff lint check",
    )

    print("\n[STEP] Running 15-seed experiments and exporting CSVs...")
    written_csvs = run_all_experiments(results_dir=ROOT_DIR / "results")
    print(f"  Exported {len(written_csvs)} CSV files to results/")

    print("\n[STEP] Generating figures F1-F9 (PNG 300 dpi + PDF)...")
    written_figs = generate_all_figures(
        results_dir=ROOT_DIR / "results",
        figures_dir=ROOT_DIR / "figures",
    )
    print(f"  Generated {len(written_figs)} figure pairs in figures/")

    _run_step([sys.executable, str(ROOT_DIR / "report" / "build_report.py")], "Build IEEE PDF & LaTeX report")
    _run_step([sys.executable, str(ROOT_DIR / "slides" / "build_slides.py")], "Build PowerPoint slides")

    verify_compliance_and_outputs()
    elapsed = time.time() - t_start
    print(f"\n[DONE] Full pipeline completed cleanly in {elapsed:.2f} s.")


if __name__ == "__main__":
    main()
