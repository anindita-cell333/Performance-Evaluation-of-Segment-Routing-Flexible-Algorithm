"""Tests for experiment sweeps, CSV determinism, and figure generation."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from flexalgo.experiments import (
    _assert_finite_dataframe,
    build_validation_6node_topology,
    run_all_experiments,
)
from flexalgo.plotting import generate_all_figures


def test_experiments_determinism_and_plotting(tmp_path: Path) -> None:
    """Verify end-to-end CSV export, byte-identical determinism, and F1-F9 plotting."""
    res_a = tmp_path / "run_a"
    res_b = tmp_path / "run_b"
    figs = tmp_path / "figs"

    out_a = run_all_experiments(results_dir=res_a, master_seed=12345, num_seeds=2)
    out_b = run_all_experiments(results_dir=res_b, master_seed=12345, num_seeds=2)

    assert set(out_a.keys()) == set(out_b.keys())
    assert len(out_a) >= 18

    # Determinism check (C4): byte-identical CSVs across identical seeds
    for key in out_a:
        assert out_a[key].read_bytes() == out_b[key].read_bytes(), f"Mismatch in {key}"

    # Verify NaN detector works
    with pytest.raises(ValueError):
        _assert_finite_dataframe(pd.DataFrame({"x": [1.0, float("nan")]}), "bad_df")

    # Verify validation 6-node helper
    v6 = build_validation_6node_topology()
    assert v6.num_routers == 6

    # Generate all figures F1-F9 in temp directory
    fig_map = generate_all_figures(results_dir=res_a, figures_dir=figs)
    assert set(fig_map.keys()) == {f"F{i}" for i in range(1, 10)}
    for paths in fig_map.values():
        assert len(paths) == 2
        for p in paths:
            assert p.exists() and p.stat().st_size > 1000
