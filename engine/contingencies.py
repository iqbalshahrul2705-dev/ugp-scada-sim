from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from engine.physics import step_frequency_euler
from engine.topology_loader import extract_assumption_value, get_seed, load_topology


@dataclass(frozen=True)
class N1CheckResult:
    substation_id: str
    load_class: str
    out_of_service_id: str
    available_backup_mva: float
    load_mva: float
    passed: bool
    reason: str


@dataclass
class ContingencyReport:
    seed: int
    contingency_type: str
    initial_freq_hz: float
    min_freq_nadir_hz: float
    min_rocof_hz_s: float
    final_freq_hz: float
    bess_dispatched_mw: float
    bess_activated_at_s: float | None
    ufls_tripped_tiers: list[str] = field(default_factory=list)
    total_shed_mw: float = 0.0
    n1_results: list[N1CheckResult] = field(default_factory=list)


def evaluate_n1_for_substation(
    topology: dict[str, Any],
    substation_id: str,
    load_mva: float,
    out_of_service_id: str | None = None,
) -> N1CheckResult:
    """Evaluate single-contingency (N-1) capacity adequacy for a target substation."""
    substations = {s["id"]: s for s in topology.get("substations", [])}
    if substation_id not in substations:
        raise KeyError(f"Unknown substation: {substation_id}")

    sub = substations[substation_id]
    load_class = str(sub.get("load_class", "unknown"))
    transformers = sub.get("transformers", [])
    alt_ties = sub.get("alternate_ties", [])

    if not transformers:
        return N1CheckResult(
            substation_id=substation_id,
            load_class=load_class,
            out_of_service_id=out_of_service_id or "NONE",
            available_backup_mva=0.0,
            load_mva=float(load_mva),
            passed=False,
            reason="No transformers configured.",
        )

    trip_id = out_of_service_id or str(transformers[0]["id"])
    remaining_xfmr_mva = 0.0
    for xfmr in transformers:
        if str(xfmr["id"]) != trip_id:
            remaining_xfmr_mva += float(extract_assumption_value(xfmr["nominal_power_mva"]))

    backup_tie_mva = 0.0
    for tie in alt_ties:
        if tie.get("backup_for") == trip_id:
            backup_tie_mva += float(extract_assumption_value(tie["capacity_mva"]))

    available_mva = remaining_xfmr_mva + backup_tie_mva
    passed = float(load_mva) <= available_mva and available_mva > 0.0
    reason = (
        f"Remaining xfmr={remaining_xfmr_mva:.1f} MVA + tie={backup_tie_mva:.1f} MVA "
        f"(available={available_mva:.1f} MVA vs load={load_mva:.1f} MVA)"
    )
    return N1CheckResult(
        substation_id=substation_id,
        load_class=load_class,
        out_of_service_id=trip_id,
        available_backup_mva=available_mva,
        load_mva=float(load_mva),
        passed=passed,
        reason=reason,
    )


def run_contingency_scenario(
    contingency_type: str,
    topology_path: str = "docs/topology.json",
    initial_load_mw: float = 250.0,
    initial_gen_mw: float = 220.0,
    initial_tie_mw: float = 30.0,
    system_inertia_mvas: float = 1200.0,
    duration_s: float = 5.0,
    dt_s: float = 0.01,
    enable_bess: bool = True,
    enable_ufls: bool = True,
    substation_loads_mva: dict[str, float] | None = None,
) -> ContingencyReport:
    """Run a deterministic contingency simulation with 100 ms BESS response & UFLS."""
    topo = load_topology(topology_path)
    seed = get_seed(topo)
    nominal_hz = float(topo["nominal_frequency_hz"])
    damping_pu = float(extract_assumption_value(topo["swing_model"]["damping_pu"]))

    bess_asset = next(
        (a for a in topo.get("generation_assets", []) if a["id"] == "BESS_GRID"), None
    )
    bess_max_mw = (
        float(extract_assumption_value(bess_asset["rated_power_mw"])) if bess_asset else 50.0
    )
    bess_delay_s = (
        float(extract_assumption_value(bess_asset["t_response_ms"])) / 1000.0
        if bess_asset
        else 0.100
    )

    solar_asset = next(
        (a for a in topo.get("generation_assets", []) if a["id"] == "SOLAR_FARM"), None
    )
    cloud_ramp_mw = (
        float(extract_assumption_value(solar_asset["cloud_ramp"]["ramp_power_mw"]))
        if solar_asset and "cloud_ramp" in solar_asset
        else 50.0
    )
    cloud_ramp_s = (
        float(extract_assumption_value(solar_asset["cloud_ramp"]["ramp_duration_ms"])) / 1000.0
        if solar_asset and "cloud_ramp" in solar_asset
        else 3.0
    )

    ufls_cfg = topo.get("ufls", {})
    reset_freq_hz = float(
        extract_assumption_value(ufls_cfg.get("reclose_or_reset_frequency_hz", 49.5))
    )
    deadtime_s = float(extract_assumption_value(ufls_cfg.get("deadtime_s", 0.100)))
    tiers = list(ufls_cfg.get("tiers", []))

    priority_order = {"commercial": 1, "mixed_industrial": 2, "wafer_fab": 3}
    tiers.sort(
        key=lambda t: (
            priority_order.get(str(t.get("target", "")), 99),
            -float(t["frequency_hz"]),
        )
    )

    freq_hz = nominal_hz
    min_freq = freq_hz
    min_rocof = 0.0
    bess_mw = 0.0
    bess_activated_at_s: float | None = None
    tripped_tiers: list[str] = []
    fired_tier_ids: set[str] = set()
    below_timer_s = 0.0
    shed_mw = 0.0

    steps = int(round(duration_s / dt_s))
    for step_idx in range(steps):
        t_s = step_idx * dt_s
        mech_mw = initial_gen_mw
        tie_mw = initial_tie_mw

        if contingency_type == "TIE_LINE_LOSS":
            tie_mw = 0.0
        elif contingency_type == "CCGT_MAIN_GT_TRIP":
            mech_mw = max(0.0, initial_gen_mw - 35.0)
        elif contingency_type == "SOLAR_CLOUD_RAMP":
            frac = min(1.0, t_s / max(cloud_ramp_s, 1e-6))
            mech_mw = max(0.0, initial_gen_mw - cloud_ramp_mw * frac)

        if enable_bess and freq_hz < nominal_hz - 0.02:
            if bess_activated_at_s is None:
                below_timer_s += dt_s
                if below_timer_s >= bess_delay_s:
                    bess_activated_at_s = round(t_s + dt_s, 4)
            if bess_activated_at_s is not None:
                deficit_now = max(0.0, initial_load_mw - (mech_mw + tie_mw))
                bess_mw = min(bess_max_mw, deficit_now)

        if enable_ufls:
            if freq_hz >= reset_freq_hz:
                fired_tier_ids.clear()
                below_timer_s = 0.0
            else:
                for tier in tiers:
                    tid = str(tier["id"])
                    if tid in fired_tier_ids:
                        continue
                    if freq_hz <= float(tier["frequency_hz"]) and t_s >= deadtime_s:
                        frac_shed = float(tier["shed_fraction_pct"]) / 100.0
                        added_shed = initial_load_mw * frac_shed * 0.25
                        shed_mw += added_shed
                        tripped_tiers.append(tid)
                        fired_tier_ids.add(tid)

        eff_load_mw = max(0.0, initial_load_mw - shed_mw)
        eff_mech_mw = mech_mw + tie_mw + bess_mw

        freq_hz, rocof = step_frequency_euler(
            freq_hz=freq_hz,
            dt_s=dt_s,
            power_mechanical_mw=eff_mech_mw,
            power_electrical_mw=eff_load_mw,
            power_load_mw=eff_load_mw,
            system_inertia_mvas=system_inertia_mvas,
            damping_pu=damping_pu,
            nominal_freq_hz=nominal_hz,
        )
        if freq_hz < min_freq:
            min_freq = freq_hz
        if rocof < min_rocof:
            min_rocof = rocof

    default_loads = substation_loads_mva or {
        "PMU": 90.0,
        "NORTH": 70.0,
        "WEST": 70.0,
        "EAST": 25.0,
        "SOUTH": 12.0,
    }
    n1_checks = [
        evaluate_n1_for_substation(topo, sub_id, load_val)
        for sub_id, load_val in default_loads.items()
    ]

    return ContingencyReport(
        seed=seed,
        contingency_type=contingency_type,
        initial_freq_hz=nominal_hz,
        min_freq_nadir_hz=min_freq,
        min_rocof_hz_s=min_rocof,
        final_freq_hz=freq_hz,
        bess_dispatched_mw=bess_mw,
        bess_activated_at_s=bess_activated_at_s,
        ufls_tripped_tiers=tripped_tiers,
        total_shed_mw=shed_mw,
        n1_results=n1_checks,
    )