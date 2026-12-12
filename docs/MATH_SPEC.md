# BL-001 - UGP 50 Hz Hybrid Microgrid Mathematical Specification

> **Educational disclaimer:** UGP, UtaraGrid Power, is a fictional Independent Power Utility (IPU) used for SCADA digital-twin education. This document is not an as-operated utility model and must not be used for equipment protection settings or real-grid operation.

## 1. Scope and units

All calculations use SI or explicitly named per-unit quantities:

- `power_mw`: active power in MW
- `reactive_mvar`: reactive power in MVAr
- `voltage_pu`: voltage magnitude in per-unit
- `freq_hz`: frequency in Hz
- `rocof_hz_s`: rate of change of frequency in Hz/s
- `inertia_h_s`: inertia constant in seconds
- `duration_ms`: duration in milliseconds
- `energy_mwh`: stored energy in MWh
- `power_rating_mw`: power rating in MW

The nominal system frequency is 50.00 Hz. Topology and constants in this document are [ASSUMPTION] values unless a measured or study-derived source is stated.

## 2. Generation and network assets

| Asset ID | Rating / configuration | [ASSUMPTION] notes |
|---|---|---|
| `CCGT_MAIN` | 220 MW total: 4 x 35 MW gas turbines and 2 x 40 MW steam turbines; natural-gas baseline, 0% H2 | Unit commitment, governors, and online inertia limits are synthetic. Replace with OEM governor models and measured combined-cycle dispatch data. |
| `OCGT_AURORA` | 90 MW OCGT, scalable to 130 MW H2-ready CCGT; hydrogen blend 0% to 75% | The H2-ready derating and dual-fuel capability are design targets, not a manufacturer guarantee. Replace with OEM MVA capability, fuel-heating-value, and derating curves. |
| `SOLAR_FARM` | 100 MW PV | Cloud-ramp shape and forecast uncertainty are synthetic. Replace with irradiance, inverter, and plant-control time series. |
| `BESS_GRID` | Configurable MW/MWh, 100 ms response `[ASSUMPTION]` | Replace with validated PCS response, droop, state-of-charge, and reserve characteristics from field tests. |
| `TNB_TIE_LINE` | 132 kV, configurable import/export limit | Default limit is 0-100 MW `[ASSUMPTION]`, and this is not a real Bulk Supply Agreement figure. Replace with approved grid code and agreement limits. |

## 3. Active power balance

For each simulation time step, active power balance shall be evaluated by:

```text
power_imbalance_mw =
    power_gen_mw
  + power_tie_mw
  + power_bess_mw
  - power_load_mw
```

Generation convention is positive for injection. `power_tie_mw` is positive for import into the UGP microgrid and negative for export. `power_bess_mw` is positive for discharge and negative for charge.

The steady-state acceptance criterion is:

```text
|power_imbalance_mw| < 0.01 MW
```

The balance may be solved with dispatch, tie-line, and BESS setpoints. BESS charging is additional load, while BESS discharging is additional generation. The PV, turbine, tie, BESS, and load values must use the same one-second or finer time base for dynamic evaluation.

## 4. Frequency swing equation

The nonlinear center-of-inertia frequency model is:

```text
2 * system_inertia_mvas / (50.0 Hz) * dfreq_hz_dt =
    power_mechanical_mw
  - power_electrical_mw
  - damping_mw
```

Equivalently:

```text
dfreq_hz_dt =
    (power_mechanical_mw - power_electrical_mw - damping_mw)
    * 50.0 Hz
    / (2 * system_inertia_mvas)
```

where:

```text
system_inertia_mvas =
    sum(online_unit_mva * unit_inertia_h_s)

damping_mw =
    damping_pu * (power_load_mw / 50.0) * (freq_hz - 50.0)
```

`damping_pu = 1.5` `[ASSUMPTION]`. `base_mva` is the [ASSUMPTION] system MVA base used for per-unit conversions; the swing equation uses the summed online-unit inertia above. The ODE shall be integrated over islanding, N-1 GT trip, and cloud-ramp events.

**Synthetic inertia assumptions:**

- Online CCGT inertia constant `inertia_h_s = 4.5 s` `[ASSUMPTION]`
- OCGT inertia constant `inertia_h_s = 3.5 s` `[ASSUMPTION]`
- Solar inverter inertia constant `inertia_h_s = 0.0 s` `[ASSUMPTION]` for an ordinary grid-following PV plant
- BESS fast-frequency response time `t_response_s = 0.100 s` `[ASSUMPTION]`
- System damping coefficient `damping_pu = 1.5` `[ASSUMPTION]`

Replace these with plant acceptance-test data, measured swing tests, governor/PSS models, and inverter frequency-watt model parameters. The online inertia in MVA-seconds must be:

```text
system_inertia_mvas =
    sum(online_unit_mva * unit_inertia_h_s)
```

The system base for per-unit conversions is `base_mva`. A commonly used initial RoCoF estimate is:

```text
rocof_initial_hz_s =
    50 Hz * power_deficit_mw
    / (2 * system_inertia_mvas)
```

This initial estimate must be checked against the full swing-equation solution. Generator tripping, solar ramps, tie-line islanding, governor response, BESS response, and UFLS actions shall be included as explicit power injections in `power_electrical_mw` or `power_mechanical_mw`.

`freq_nadir_hz` is the minimum numerical solution of `freq_hz(t)` after a disturbance. `rocof_hz_s(t)` is `dfreq_hz_dt`.

## 5. Simplified voltage sag estimation

The voltage sag screen shall use a radial source-fault approximation:

```text
voltage_sag_pu =
    source_voltage_pu
    * fault_location_impedance_pu
    / (source_impedance_pu + fault_location_impedance_pu)
```

At the point of evaluation, use:

```text
source_impedance_pu =
    base_mva / short_circuit_mva

fault_location_impedance_pu =
    source_z_to_bus_pu + faulted_line_z_pu
```

The simplified network estimate is:

```text
voltage_sag_pu =
    1.0
    / (1.0 + source_impedance_pu / fault_location_impedance_pu)
```

with 1.0 pu pre-fault voltage `[ASSUMPTION]`. This screen excludes load dynamics, motor infeed, distributed inverter response, and fault-clearance interaction. Replace with positive/negative/zero-sequence short-circuit studies, fault impedance, relay operating time, and EMT or RMS/phasor dynamic simulations.

## 6. SEMI F47 voltage ride-through curve

The following thresholds are the **exact** compliance table used by BL-001:

| Minimum retained voltage during event | Maximum duration `duration_ms` |
|---:|---:|
| 50% voltage | 200 ms |
| 70% voltage | 500 ms |
| 80% voltage | 1000 ms |
| 90% voltage | continuous |

Compliance shall be evaluated from the measured or estimated minimum voltage and event duration:

```text
if retained_voltage_pct >= 90.0:
    compliant = true
elif retained_voltage_pct >= 80.0:
    compliant = duration_ms <= 1000 ms
elif retained_voltage_pct >= 70.0:
    compliant = duration_ms <= 500 ms
elif retained_voltage_pct >= 50.0:
    compliant = duration_ms <= 200 ms
else:
    compliant = false
```

This is a conservative stepwise interpretation of the tabulated threshold curve. The implementation shall evaluate the minimum voltage over the event duration rather than the pre-fault or post-fault voltage. An event below 50% for any non-zero duration is a SEMI F47 violation under this BL-001 table. Replace this educational threshold logic with the wafer-fab equipment curve and contractually approved ride-through requirement. Bright red or amber HMI states are reserved for SEMI F47 violations and active alarms.

## 7. Hydrogen blend and CO2 intensity

Let `hydrogen_blend_pct` be the volumetric hydrogen fraction from 0% to 75%. The `[ASSUMPTION]` lower heating values are `lhv_h2 = 10.8 MJ/Nm3` and `lhv_ch4 = 35.8 MJ/Nm3`. Convert the volumetric hydrogen fraction to an energy fraction before calculating CO2 intensity:

```text
hydrogen_blend_ratio = hydrogen_blend_pct / 100
e_h2 =
    (hydrogen_blend_ratio * lhv_h2)
    / (hydrogen_blend_ratio * lhv_h2
       + (1 - hydrogen_blend_ratio) * lhv_ch4)
co2_intensity_kg_per_mwh =
    baseline_co2_kg_per_mwh
    * (1 - e_h2)
```

At 75% H2 by volume, `e_h2 = 8.1 / (8.1 + 8.95) â‰ˆ 0.475`, giving approximately a 47.5% CO2 reduction. At 0% H2 by volume, `e_h2 = 0` and the CO2 reduction is 0%.

```text
co2_reduction_pct = 100 * e_h2
```

The hydrogen blend must be bounded:

```text
0 <= hydrogen_blend_pct <= 75
```

The baseline `co2_intensity_kg_per_mwh` is [ASSUMPTION]. Replace it with plant heat-rate, fuel-composition, lifecycle or operational-emissions model, and supplier metering. The 75% hydrogen blend maximum and lower heating values are also [ASSUMPTION]; replace with OEM combustion, NOx, flame stability, fuel mass-flow, and emissions test curves.

## 8. Transformer synthetic impedances

The following initial transformer impedances are [ASSUMPTION]. Replace each value with factory nameplate data and an impedance study.

| Substation | Transformer arrangement | Nominal MVA | Initial `%Z` [ASSUMPTION] | Replacement source |
|---|---|---:|---:|---|
| `PMU` | 2 x 120 MVA 132/33/11 kV interconnection transformers `[ASSUMPTION]` | 2 x 120 MVA | 12.0% | Short-circuit study and transformer test report |
| `NORTH` | 132/33 kV | 2 x 90 MVA | 12.5% | Nameplate, factory test, and protection study |
| `WEST` | 132/33 kV | 2 x 90 MVA | 12.5% | Nameplate, factory test, and protection study |
| `EAST` | 90 MVA 132/33 kV + 30 MVA 33/11 kV `[ASSUMPTION]` | 90 MVA + 30 MVA | 12.5% / 10.0% | Nameplate, factory test, and protection study |
| `SOUTH` | 2 x 15 MVA 33/11 kV transformers `[ASSUMPTION]` | 2 x 15 MVA | 8.0% | Nameplate, factory test, and protection study |

PMU and SOUTH each have two redundant transformers in this synthetic topology; N-1 capacity is the sum of remaining online transformer ratings after one transformer outage. The remaining transformers shall pass each load case at no more than 100% of their N-1 capability `[ASSUMPTION]`. Replace with approved thermal ratings, ambient derating, cooling state, and operational loading limits.

## 9. Under-Frequency Load Shedding (UFLS)

UFLS is evaluated only as a synthetic educational control model. Replace all thresholds and block sizes with an approved utility protection study.

| Tier | Trip frequency `freq_hz` [ASSUMPTION] | Shed block | Shedding priority |
|---|---:|---|---|
| `UFLS_1` | 49.20 Hz | 10% of non-critical commercial load | First |
| `UFLS_2` | 49.00 Hz | 10% of non-critical commercial load | Second |
| `UFLS_3` | 48.80 Hz | 15% of remaining non-critical commercial load | Third |
| `UFLS_4` | 48.60 Hz | 10% of wafer-fab load | Fourth |
| `UFLS_5` | 48.40 Hz | 15% of wafer-fab load | Fifth |

The implementation shall only shed a tier when:

```text
freq_hz <= tier.freq_hz
AND tier.deadtime_s elapsed
AND tier.armed == true
```

Tier deadtime is 0.100 s `[ASSUMPTION]`. A tier shall not re-arm until frequency exceeds `49.50 Hz` `[ASSUMPTION]` and a defined reset delay passes.

Commercial loads are sheddable before wafer-fab loads. Wafer-fab load remains the protected final priority and shall be shed only after all higher-priority commercial blocks are exhausted. Any UFLS model used as an actual protection setting requires an approved relay coordination study and measured frequency response.

Substation load classes are assigned in `topology.json`: SOUTH is `commercial`, PMU and EAST are `mixed_industrial`, and NORTH and WEST are `wafer_fab`. UFLS commercial tiers therefore shed SOUTH before the wafer-fab loads at NORTH and WEST.
