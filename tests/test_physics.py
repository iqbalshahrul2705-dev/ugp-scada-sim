from __future__ import annotations

import json
from pathlib import Path

import pytest

from engine.physics import (
    compute_h2_co2_impact,
    compute_initial_rocof_hz_s,
    compute_power_imbalance_mw,
    evaluate_semi_f47,
    is_steady_state_balanced,
    select_ufls_shed_targets,
    step_frequency_euler,
)
from engine.topology_loader import (
    extract_assumption_value,
    get_seed,
    load_topology,
)


TOPOLOGY_PATH = Path(__file__).resolve().parents[1] / "docs" / "topology.json"


def test_active_power_balance_and_steady_state_tolerance() -> None:
    imbalance_mw = compute_power_imbalance_mw(
        power_gen_mw=220.0,
        power_tie_mw=20.0,
        power_bess_mw=10.0,
        power_load_mw=250.0,
    )

    assert imbalance_mw == pytest.approx(0.0)
    assert is_steady_state_balanced(imbalance_mw)
    assert is_steady_state_balanced(0.009)
    assert not is_steady_state_balanced(0.01)


def test_positive_generation_deficit_drops_frequency_and_has_a_nadir() -> None:
    initial_rocof_hz_s = compute_initial_rocof_hz_s(
        power_deficit_mw=20.0,
        system_inertia_mvas=500.0,
    )
    assert initial_rocof_hz_s < 0.0
    assert initial_rocof_hz_s == pytest.approx(-1.0)

    freq_hz = 50.0
    frequency_samples_hz = [freq_hz]
    for _ in range(100):
        freq_hz, rocof_hz_s = step_frequency_euler(
            freq_hz=freq_hz,
            dt_s=0.01,
            power_mechanical_mw=230.0,
            power_electrical_mw=250.0,
            power_load_mw=250.0,
            system_inertia_mvas=500.0,
        )
        assert rocof_hz_s < 0.0
        frequency_samples_hz.append(freq_hz)

    assert frequency_samples_hz[1] < frequency_samples_hz[0]
    assert min(frequency_samples_hz) < 50.0
    assert frequency_samples_hz[-1] == min(frequency_samples_hz)


@pytest.mark.parametrize(
    ("retained_voltage_pct", "duration_ms", "expected_compliant"),
    [
        (90.0, 10_000.0, True),
        (80.0, 1_000.0, True),
        (80.0, 1_000.1, False),
        (70.0, 500.0, True),
        (70.0, 500.1, False),
        (50.0, 200.0, True),
        (50.0, 200.1, False),
        (49.99, 1.0, False),
    ],
)
def test_semi_f47_bands(
    retained_voltage_pct: float,
    duration_ms: float,
    expected_compliant: bool,
) -> None:
    result = evaluate_semi_f47(retained_voltage_pct, duration_ms)

    assert result.compliant is expected_compliant


def test_hydrogen_blend_co2_reduction_and_range() -> None:
    zero_blend = compute_h2_co2_impact(
        hydrogen_blend_pct=0.0,
        baseline_co2_kg_per_mwh=500.0,
    )
    assert zero_blend["co2_reduction_pct"] == pytest.approx(0.0)

    maximum_blend = compute_h2_co2_impact(
        hydrogen_blend_pct=75.0,
        baseline_co2_kg_per_mwh=500.0,
    )
    assert maximum_blend["co2_reduction_pct"] == pytest.approx(47.51, abs=0.01)

    for hydrogen_blend_pct in (-0.01, 75.01):
        with pytest.raises(ValueError):
            compute_h2_co2_impact(
                hydrogen_blend_pct=hydrogen_blend_pct,
                baseline_co2_kg_per_mwh=500.0,
            )


def test_ufls_sheds_by_load_class_priority_and_respects_reset_frequency() -> None:
    topology = load_topology(TOPOLOGY_PATH)
    tiers = topology["ufls"]["tiers"]

    shed_targets = select_ufls_shed_targets(
        freq_hz=48.0,
        deadtime_elapsed=True,
        armed=True,
        tiers=tiers,
    )

    assert [tier["target"] for tier in shed_targets] == [
        "commercial",
        "commercial",
        "mixed_industrial",
        "mixed_industrial",
        "wafer_fab",
    ]
    assert (
        select_ufls_shed_targets(
            freq_hz=49.50,
            deadtime_elapsed=True,
            armed=True,
            tiers=tiers,
        )
        == []
    )


def test_topology_loader_reads_schema_values_and_default_seed(tmp_path: Path) -> None:
    topology = load_topology(TOPOLOGY_PATH)

    assert topology["nominal_frequency_hz"] == 50.0
    assert extract_assumption_value(topology["swing_model"]["damping_pu"]) == 1.5
    assert get_seed(topology) == 42
    assert get_seed({}) == 42

    invalid_path = tmp_path / "invalid_topology.json"
    invalid_path.write_text(json.dumps({"nominal_frequency_hz": 50.0}), encoding="utf-8")
    with pytest.raises(KeyError, match="Missing required topology keys"):
        load_topology(invalid_path)
