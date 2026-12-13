from __future__ import annotations

from pathlib import Path

import pytest

from engine.contingencies import (
    evaluate_n1_for_substation,
    run_contingency_scenario,
)
from engine.topology_loader import load_topology


TOPOLOGY_PATH = Path(__file__).resolve().parents[1] / "docs" / "topology.json"


@pytest.mark.parametrize(
    "contingency_type",
    ["TIE_LINE_LOSS", "CCGT_MAIN_GT_TRIP", "SOLAR_CLOUD_RAMP"],
)
def test_contingency_scenarios_are_deterministic_and_drop_frequency(
    contingency_type: str,
) -> None:
    report = run_contingency_scenario(
        contingency_type=contingency_type,
        topology_path=str(TOPOLOGY_PATH),
    )
    repeated_report = run_contingency_scenario(
        contingency_type=contingency_type,
        topology_path=str(TOPOLOGY_PATH),
    )

    assert report.seed == 42
    assert report.min_freq_nadir_hz < 50.0
    assert report == repeated_report


def test_bess_dispatches_after_approximately_100_ms() -> None:
    report = run_contingency_scenario(
        contingency_type="TIE_LINE_LOSS",
        topology_path=str(TOPOLOGY_PATH),
        enable_ufls=False,
    )

    assert report.bess_activated_at_s == pytest.approx(0.14, abs=0.02)
    assert report.bess_dispatched_mw > 0.0


def test_ufls_trips_tiers_in_load_class_priority_order() -> None:
    topology = load_topology(TOPOLOGY_PATH)
    report = run_contingency_scenario(
        contingency_type="TIE_LINE_LOSS",
        topology_path=str(TOPOLOGY_PATH),
        initial_gen_mw=0.0,
        enable_bess=False,
    )
    target_by_id = {
        tier["id"]: tier["target"] for tier in topology["ufls"]["tiers"]
    }

    tripped_targets = [target_by_id[tier_id] for tier_id in report.ufls_tripped_tiers]
    assert tripped_targets == [
        "commercial",
        "commercial",
        "mixed_industrial",
        "mixed_industrial",
        "wafer_fab",
    ]


def test_east_t1_n1_check_includes_backup_tie_and_detects_overload() -> None:
    topology = load_topology(TOPOLOGY_PATH)

    within_capacity = evaluate_n1_for_substation(
        topology=topology,
        substation_id="EAST",
        load_mva=90.0,
        out_of_service_id="EAST_T1",
    )
    overloaded = evaluate_n1_for_substation(
        topology=topology,
        substation_id="EAST",
        load_mva=90.01,
        out_of_service_id="EAST_T1",
    )

    assert within_capacity.available_backup_mva == pytest.approx(90.0)
    assert within_capacity.passed
    assert "tie=60.0 MVA" in within_capacity.reason
    assert not overloaded.passed
    assert overloaded.load_mva > overloaded.available_backup_mva
