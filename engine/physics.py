from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SemiF47Result:
    compliant: bool
    matched_rule: str
    retained_voltage_pct: float
    duration_ms: float


def compute_power_imbalance_mw(
    power_gen_mw: float,
    power_tie_mw: float,
    power_bess_mw: float,
    power_load_mw: float,
) -> float:
    """Evaluate active power balance: Gen + Tie + BESS - Load (MW)."""
    return float(power_gen_mw + power_tie_mw + power_bess_mw - power_load_mw)


def is_steady_state_balanced(imbalance_mw: float, tolerance_mw: float = 0.01) -> bool:
    """Check steady-state acceptance criterion |imbalance| < 0.01 MW."""
    return abs(float(imbalance_mw)) < float(tolerance_mw)


def compute_damping_mw(
    freq_hz: float,
    power_load_mw: float,
    damping_pu: float = 1.5,
    nominal_freq_hz: float = 50.0,
) -> float:
    """Compute frequency-dependent load damping power in MW."""
    return float(
        damping_pu * (power_load_mw / nominal_freq_hz) * (freq_hz - nominal_freq_hz)
    )


def compute_swing_rocof_hz_s(
    power_mechanical_mw: float,
    power_electrical_mw: float,
    damping_mw: float,
    system_inertia_mvas: float,
    nominal_freq_hz: float = 50.0,
) -> float:
    """Compute df/dt (Hz/s) from center-of-inertia swing equation."""
    if system_inertia_mvas <= 0.0:
        raise ValueError("system_inertia_mvas must be positive.")
    return float(
        (power_mechanical_mw - power_electrical_mw - damping_mw)
        * nominal_freq_hz
        / (2.0 * system_inertia_mvas)
    )


def compute_initial_rocof_hz_s(
    power_deficit_mw: float,
    system_inertia_mvas: float,
    nominal_freq_hz: float = 50.0,
) -> float:
    """Compute initial RoCoF at t=0+ for a positive generation deficit (negative RoCoF)."""
    if system_inertia_mvas <= 0.0:
        raise ValueError("system_inertia_mvas must be positive.")
    return float(-nominal_freq_hz * power_deficit_mw / (2.0 * system_inertia_mvas))


def step_frequency_euler(
    freq_hz: float,
    dt_s: float,
    power_mechanical_mw: float,
    power_electrical_mw: float,
    power_load_mw: float,
    system_inertia_mvas: float,
    damping_pu: float = 1.5,
    nominal_freq_hz: float = 50.0,
) -> tuple[float, float]:
    """Advance frequency by dt_s using explicit Euler; returns (next_freq_hz, rocof_hz_s)."""
    if dt_s <= 0.0:
        raise ValueError("dt_s must be positive.")
    damping_mw = compute_damping_mw(
        freq_hz=freq_hz,
        power_load_mw=power_load_mw,
        damping_pu=damping_pu,
        nominal_freq_hz=nominal_freq_hz,
    )
    rocof = compute_swing_rocof_hz_s(
        power_mechanical_mw=power_mechanical_mw,
        power_electrical_mw=power_electrical_mw,
        damping_mw=damping_mw,
        system_inertia_mvas=system_inertia_mvas,
        nominal_freq_hz=nominal_freq_hz,
    )
    next_freq = float(freq_hz + rocof * dt_s)
    return next_freq, rocof


def evaluate_semi_f47(retained_voltage_pct: float, duration_ms: float) -> SemiF47Result:
    """Evaluate SEMI F47 stepwise ride-through compliance."""
    if duration_ms < 0.0:
        raise ValueError("duration_ms cannot be negative.")

    if retained_voltage_pct >= 90.0:
        return SemiF47Result(True, "continuous_ge_90pct", retained_voltage_pct, duration_ms)
    if retained_voltage_pct >= 80.0:
        ok = duration_ms <= 1000.0
        return SemiF47Result(ok, "band_80pct_le_1000ms", retained_voltage_pct, duration_ms)
    if retained_voltage_pct >= 70.0:
        ok = duration_ms <= 500.0
        return SemiF47Result(ok, "band_70pct_le_500ms", retained_voltage_pct, duration_ms)
    if retained_voltage_pct >= 50.0:
        ok = duration_ms <= 200.0
        return SemiF47Result(ok, "band_50pct_le_200ms", retained_voltage_pct, duration_ms)

    return SemiF47Result(False, "violation_lt_50pct", retained_voltage_pct, duration_ms)


def compute_h2_co2_impact(
    hydrogen_blend_pct: float,
    baseline_co2_kg_per_mwh: float,
    lhv_h2_mj_nm3: float = 10.8,
    lhv_ch4_mj_nm3: float = 35.8,
    max_blend_pct: float = 75.0,
) -> dict[str, float]:
    """Compute volumetric-to-energy H2 fraction and resulting CO2 intensity / reduction."""
    if not (0.0 <= hydrogen_blend_pct <= max_blend_pct):
        raise ValueError(
            f"hydrogen_blend_pct ({hydrogen_blend_pct}) must be within [0.0, {max_blend_pct}]."
        )
    v_h2 = hydrogen_blend_pct / 100.0
    h2_energy = v_h2 * lhv_h2_mj_nm3
    ch4_energy = (1.0 - v_h2) * lhv_ch4_mj_nm3
    e_h2 = h2_energy / (h2_energy + ch4_energy)

    co2_intensity = baseline_co2_kg_per_mwh * (1.0 - e_h2)
    co2_reduction_pct = 100.0 * e_h2
    return {
        "v_h2": float(v_h2),
        "e_h2": float(e_h2),
        "co2_intensity_kg_per_mwh": float(co2_intensity),
        "co2_reduction_pct": float(co2_reduction_pct),
    }


def select_ufls_shed_targets(
    freq_hz: float,
    deadtime_elapsed: bool,
    armed: bool,
    tiers: list[dict[str, object]],
    reset_freq_hz: float = 49.50,
) -> list[dict[str, object]]:
    """Return UFLS tiers eligible to trip in priority order (commercial -> mixed -> wafer_fab)."""
    if freq_hz >= reset_freq_hz or not armed or not deadtime_elapsed:
        return []

    priority_rank = {
        "commercial": 1,
        "mixed_industrial": 2,
        "wafer_fab": 3,
    }
    eligible = [
        tier for tier in tiers if freq_hz <= float(tier["frequency_hz"])
    ]
    eligible.sort(
        key=lambda t: (
            priority_rank.get(str(t.get("target", "")), 99),
            -float(t["frequency_hz"]),
        )
    )
    return eligible