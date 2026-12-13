# BL-001 - UGP 50 Hz Hybrid Microgrid Mathematical Specification

> **Educational disclaimer:** UGP (UtaraGrid Power) is a fictional Independent Power Utility (IPU) created for SCADA digital-twin education. All modeled capacities, impedances, limits, and thresholds in this document are synthetic `[ASSUMPTION]` values and must not be used for real equipment protection settings or utility operations.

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

The nominal system frequency is `50.00 Hz`. All topology parameters, asset ratings, and constants below are `[ASSUMPTION]` values unless replaced by validated site data.

## 2. Generation and network assets

| Asset ID | Synthetic rating / configuration `[ASSUMPTION]` | Replacement source |
|---|---|---|
| `CCGT_MAIN` | 220 MW total (4 x 35 MW GT + 2 x 40 MW ST); natural-gas baseline, 0% H2 `[ASSUMPTION]` | OEM governor models and measured combined-cycle dispatch data |
| `OCGT_AURORA` | 90 MW OCGT, scalable to 130 MW H2-ready CCGT; 0% to 75% H2 by volume `[ASSUMPTION]` | OEM MVA capability, fuel heating value, and combustion derating curves |
| `SOLAR_FARM` | 100 MW utility-scale PV `[ASSUMPTION]` | Site irradiance, inverter capability, and plant-control time series |
| `BESS_GRID` | 50 MW / 100 MWh configurable; 100 ms fast frequency response `[ASSUMPTION]` | Validated PCS step response, droop, usable SoC, and field test data |
| `TNB_TIE_LINE` | 132 kV hot tie; configurable import/export limit 0-100 MW `[ASSUMPTION]` (not a real BSA figure) | Approved grid code and contractual Bulk Supply Agreement limits |

## 3. Active power balance

For each simulation time step, active power balance is evaluated by:

```text
power_imbalance_mw =
    power_gen_mw
  + power_tie_mw
  + power_bess_mw
  - power_load_mw
```

Sign convention:
- `power_gen_mw >= 0` for local generation injection.
- `power_tie_mw > 0` for import into UGP; `< 0` for export.
- `power_bess_mw > 0` for discharge; `< 0` for charge.

Steady-state acceptance criterion:

```text
|power_imbalance_mw| < 0.01 MW
```

## 4. Frequency swing equation

The center-of-inertia frequency dynamic model is:

```text
2 * system_inertia_mvas / 50.0 * dfreq_hz_dt =
    power_mechanical_mw
  - power_electrical_mw
  - damping_mw
```

Equivalently:

```text
dfreq_hz_dt =
    (power_mechanical_mw - power_electrical_mw - damping_mw)
    * 50.0
    / (2 * system_inertia_mvas)
```

where:

```text
system_inertia_mvas =
    sum(online_unit_mva * unit_inertia_h_s)

damping_mw =
    damping_pu * (power_load_mw / 50.0) * (freq_hz - 50.0)
```

**Synthetic dynamic constants:**
- System per-unit MVA base `base_mva = 500.0 MVA` `[ASSUMPTION]`
- Online CCGT inertia constant `inertia_h_s = 4.5 s` `[ASSUMPTION]`
- Online OCGT inertia constant `inertia_h_s = 3.5 s` `[ASSUMPTION]`
- Grid-following PV inverter inertia constant `inertia_h_s = 0.0 s` `[ASSUMPTION]`
- BESS fast-frequency response time `t_response_s = 0.100 s` `[ASSUMPTION]`
- Load frequency damping coefficient `damping_pu = 1.5` `[ASSUMPTION]`

Replace these with plant acceptance tests, measured swing tests, OEM governor/PSS models, and inverter frequency-watt curves.

Define a positive generation deficit (load exceeding generation after islanding, GT trip, or solar cloud drop) as:

```text
power_deficit_mw = power_electrical_mw - power_mechanical_mw
```

Because a positive generation deficit (`power_deficit_mw > 0`) causes system frequency to **fall**, the initial RoCoF at `t = 0+` (when `freq_hz = 50.0 Hz` and `damping_mw = 0`) is negative:

```text
rocof_initial_hz_s =
    -50.0 * power_deficit_mw
    / (2 * system_inertia_mvas)
```

Conversely, a sudden load rejection (`power_deficit_mw < 0`) produces a positive RoCoF (frequency rise). `freq_nadir_hz` is the minimum of `freq_hz(t)` over the disturbance horizon, and `rocof_hz_s(t) = dfreq_hz_dt`.

## 5. Simplified voltage sag estimation

The voltage sag screen uses a radial voltage-divider approximation with `1.0 pu` pre-fault voltage `[ASSUMPTION]`:

```text
source_impedance_pu = base_mva / short_circuit_mva
fault_location_impedance_pu = source_z_to_bus_pu + faulted_line_z_pu

voltage_sag_pu =
    1.0
    / (1.0 + source_impedance_pu / fault_location_impedance_pu)
```

Replace with full positive/negative/zero-sequence short-circuit studies, relay clearing times, and EMT/RMS dynamic simulations for real utility work.

## 6. SEMI F47 voltage ride-through curve

The exact stepwise compliance thresholds used by `ugp-scada-sim` are:

| Minimum retained voltage during event | Maximum duration `duration_ms` |
|---:|---:|
| 50% voltage | 200 ms |
| 70% voltage | 500 ms |
| 80% voltage | 1000 ms |
| >= 90% voltage | continuous |

Stepwise compliance logic:

```text
if retained_voltage_pct >= 90.0:
    compliant = true
elif retained_voltage_pct >= 80.0:
    compliant = duration_ms <= 1000
elif retained_voltage_pct >= 70.0:
    compliant = duration_ms <= 500
elif retained_voltage_pct >= 50.0:
    compliant = duration_ms <= 200
else:
    compliant = false
```

Any retained voltage below 50% for a non-zero duration is a SEMI F47 violation. Replace with customer-specific semiconductor tool ride-through specifications where applicable.

## 7. Hydrogen blend and CO2 intensity

For `OCGT_AURORA` only (`CCGT_MAIN` remains at 0% H2 natural-gas baseline), let `hydrogen_blend_pct` be the volumetric hydrogen fraction bounded by `0 <= hydrogen_blend_pct <= 75` `[ASSUMPTION]`.

Using synthetic lower heating values `lhv_h2 = 10.8 MJ/Nm3` and `lhv_ch4 = 35.8 MJ/Nm3` `[ASSUMPTION]`, convert volumetric fraction `v_h2` to energy fraction `e_h2`:

```text
v_h2 = hydrogen_blend_pct / 100.0
e_h2 = (v_h2 * lhv_h2) / (v_h2 * lhv_h2 + (1.0 - v_h2) * lhv_ch4)

co2_intensity_kg_per_mwh = baseline_co2_kg_per_mwh * (1.0 - e_h2)
co2_reduction_pct = 100.0 * e_h2
```

Verification check points:
- At `0%` H2 by volume: `e_h2 = 0.0`, CO2 reduction = `0.00%`.
- At `75%` H2 by volume: `e_h2 = 8.10 / (8.10 + 8.95) ~ 0.4751`, CO2 reduction ~ `47.51%`.

Replace `baseline_co2_kg_per_mwh` and LHV assumptions with OEM heat-rate curves, fuel gas chromatography, and operational emissions metering.

## 8. Substations, transformer synthetic impedances, and N-1 criteria

All transformer MVA ratings, impedance percentages (`%Z`), and alternate tie ratings below are `[ASSUMPTION]` values. Replace with factory nameplate data, short-circuit studies, and thermal loading ratings.

| Substation | Load class `[ASSUMPTION]` | Synthetic transformer / backup arrangement `[ASSUMPTION]` | `%Z` `[ASSUMPTION]` | N-1 supply path |
|---|---|---|---|---|
| `PMU` | `mixed_industrial` | 2 x 120 MVA (132/33/11 kV) | 12.0% | Remaining 120 MVA transformer (120 MVA N-1) |
| `NORTH` | `wafer_fab` | 2 x 90 MVA (132/33 kV) | 12.5% | Remaining 90 MVA transformer (90 MVA N-1) |
| `WEST` | `wafer_fab` | 2 x 90 MVA (132/33 kV) | 12.5% | Remaining 90 MVA transformer (90 MVA N-1) |
| `EAST` | `mixed_industrial` | 1 x 90 MVA (132/33 kV) + 1 x 30 MVA (33/11 kV) + 60 MVA 33 kV inter-substation tie from `PMU` | 12.5% / 10.0% | If `EAST_T1` (132/33 kV) trips, the 33 kV bus transfers to the 60 MVA 33 kV tie from `PMU` (which also feeds `EAST_T2` 33/11 kV). If `EAST_T2` trips, 33 kV load stays on `EAST_T1` while 11 kV load transfers via local 11 kV ring tie (15 MVA `[ASSUMPTION]`). |
| `SOUTH` | `commercial` | 2 x 15 MVA (33/11 kV) | 8.0% | Remaining 15 MVA transformer (15 MVA N-1) |

A substation passes N-1 if its post-contingency load is `<= 100%` of the remaining online transformer or alternate tie capacity `[ASSUMPTION]`.

## 9. Under-Frequency Load Shedding (UFLS)

UFLS tiers strictly follow substation `load_class` priority (`commercial` -> `mixed_industrial` -> `wafer_fab`) so non-critical commercial buses (`SOUTH`) and mixed industrial buses (`PMU`, `EAST`) shed before protected wafer-fab buses (`NORTH`, `WEST`). All thresholds and shed fractions are `[ASSUMPTION]`.

| Tier | Trip frequency `freq_hz` `[ASSUMPTION]` | Shed fraction | Target `load_class` | Mapped substations |
|---|---:|---:|---|---|
| `UFLS_1` | 49.20 Hz | 15% of target class | `commercial` | `SOUTH` |
| `UFLS_2` | 49.00 Hz | 20% of target class | `commercial` | `SOUTH` |
| `UFLS_3` | 48.80 Hz | 15% of target class | `mixed_industrial` | `PMU`, `EAST` |
| `UFLS_4` | 48.60 Hz | 15% of target class | `mixed_industrial` | `PMU`, `EAST` |
| `UFLS_5` | 48.40 Hz | 10% of target class | `wafer_fab` | `NORTH`, `WEST` |

A tier trips only when `freq_hz <= tier.frequency_hz`, `tier.deadtime_s` (`0.100 s` `[ASSUMPTION]`) has elapsed, and `tier.armed == true`. Tiers reset only after `freq_hz >= 49.50 Hz` `[ASSUMPTION]` and reset delay expires. Replace all settings with an approved utility protection coordination study.