"""Tests for the Python JSON bridge used by the Go backend."""

from __future__ import annotations

import json

import pytest

from flexalgo.bridge import main as bridge_main
from flexalgo.bridge import simulate_payload, validate_6node_payload


def test_bridge_simulate_and_unreachable_reasons() -> None:
    """Verify live bridge output structure, path fields, and unreachable explanations."""
    payload = simulate_payload(
        seed=42, num_routers=12, num_flex_algos=2, excluded_pct=0.15, support_pct=0.75
    )
    assert payload["source"] == "live_python_simulation"
    assert payload["config"]["num_routers"] == 12
    assert len(payload["routers"]) == 12
    assert set(payload["algorithms"].keys()) == {"0", "128", "129"}

    a128 = payload["algorithms"]["128"]
    # Known path 3 -> 9 from demo.py must match identically
    assert a128["paths"]["3"]["9"]["path"] == [3, 6, 1, 9]
    assert a128["paths"]["3"]["9"]["delay_ms"] == pytest.approx(8.26, abs=0.05)

    # Unsupported router 2 in Algo 128 (seed 42, support 0.75) must explain src_unsupported
    assert payload["algorithms"]["128"]["unreachable_reasons"]["2"]["3"]["code"] == "src_unsupported"


def test_bridge_validation_and_cli_errors(capsys) -> None:
    """Verify 6-node validation endpoint and strict CLI input rejection."""
    val = validate_6node_payload()
    assert val["all_passed"] is True
    assert len(val["checks"]) == 3

    with pytest.raises(ValueError):
        simulate_payload(num_routers=4)
    with pytest.raises(ValueError):
        simulate_payload(num_flex_algos=3)
    with pytest.raises(ValueError):
        simulate_payload(excluded_pct=0.8)

    rc_ok = bridge_main(["validate-6node"])
    assert rc_ok == 0
    out = json.loads(capsys.readouterr().out)
    assert out["all_passed"] is True

    rc_bad = bridge_main(["simulate", "--routers", "99"])
    assert rc_bad == 2
