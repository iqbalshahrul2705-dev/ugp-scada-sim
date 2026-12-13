from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from engine.physics import step_frequency_euler
from engine.topology_loader import extract_assumption_value, get_seed, load_topology


@dataclass
class SimulationSummary:
    seed: int
    initial_freq_hz: float
    min_freq_nadir_hz: float
    min_rocof_hz_s: float
    final_freq_hz: float
    samples: int


def run_frequency_disturbance(
    topology_path: str = "docs/topology.json",
    initial_load_mw: float = 250.0,
    loss_mw: float = 40.0,
    system_inertia_mvas: float = 1200.0,
    duration_s: float = 5.0,
    dt_s: float = 0.01,
) -> SimulationSummary:
    """Run a deterministic step-disturbance simulation on the synthetic UGP model."""
    topo: dict[str, Any] = load_topology(topology_path)
    seed = get_seed(topo)
    nominal_hz = float(topo["nominal_frequency_hz"])
    damping_pu = float(extract_assumption_value(topo["swing_model"]["damping_pu"]))

    freq_hz = nominal_hz
    min_freq = freq_hz
    min_rocof = 0.0

    steps = int(round(duration_s / dt_s))
    power_electrical_mw = initial_load_mw
    power_mechanical_mw = max(0.0, initial_load_mw - loss_mw)

    for _ in range(steps):
        freq_hz, rocof = step_frequency_euler(
            freq_hz=freq_hz,
            dt_s=dt_s,
            power_mechanical_mw=power_mechanical_mw,
            power_electrical_mw=power_electrical_mw,
            power_load_mw=initial_load_mw,
            system_inertia_mvas=system_inertia_mvas,
            damping_pu=damping_pu,
            nominal_freq_hz=nominal_hz,
        )
        if freq_hz < min_freq:
            min_freq = freq_hz
        if rocof < min_rocof:
            min_rocof = rocof

    return SimulationSummary(
        seed=seed,
        initial_freq_hz=nominal_hz,
        min_freq_nadir_hz=min_freq,
        min_rocof_hz_s=min_rocof,
        final_freq_hz=freq_hz,
        samples=steps,
    )