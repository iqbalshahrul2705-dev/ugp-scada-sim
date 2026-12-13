---
mode: agent
description: Generate the UGP 50Hz Hybrid Microgrid Math Specification and Topology JSON
---

You are a senior Power Systems & Microgrid Protection Engineer.
Create two files for `BL-001`:
1. `docs/MATH_SPEC.md`
2. `docs/topology.json`

### Required Technical Scope
- **Generation Assets (Fictional UGP inspired by northern Malaysia IPU):**
  - `CCGT_MAIN`: 220 MW (4x35 MW GT + 2x40 MW ST)
  - `OCGT_AURORA`: 90 MW OCGT scalable to 130 MW H2-ready CCGT (0% to 75% hydrogen blend)
  - `SOLAR_FARM`: 100 MW utility-scale PV (with cloud-ramp disturbance model)
  - `BESS_GRID`: configurable MW/MWh fast frequency response (`t_response` ~100 ms `[ASSUMPTION]`)
  - `TNB_TIE_LINE`: 132 kV hot connection with configurable import/export limit (`TNB_TIE_LIMIT_MW`, default 0-100 MW `[ASSUMPTION]`) + islanding trip switch.
- **5 Substations (N-1 Redundancy Model):**
  - `PMU` (132/33/11 kV), `NORTH` (132/33 kV, 2x90 MVA), `WEST` (132/33 kV, 2x90 MVA), `EAST` (90 MVA + 30 MVA), `SOUTH` (33/11 kV, 15 MVA).
- **Required Equations in `docs/MATH_SPEC.md`:**
  1. Active power balance (`|P_gen + P_tie + P_bess - P_load| < 0.01 MW`).
  2. Swing equation for frequency nadir and RoCoF (Hz/s) during islanding / N-1 GT trip / solar cloud ramp.
  3. Simplified voltage sag estimation & **SEMI F47** wafer-fab ride-through compliance curve thresholds (exact voltage % vs duration ms table).
  4. Hydrogen blend ratio (0-75%) CO2 intensity reduction formula.
  5. Under-Frequency Load Shedding (UFLS) priority tiers (shedding non-critical commercial buses before wafer-fab buses).

### Strict Boundaries
- Do NOT write Python or TypeScript implementation code yet.
- Explicitly mark every synthetic constant (e.g., inertia constant `H`, transformer `%Z`, UFLS thresholds) with `[ASSUMPTION]` and explain how a utility engineer would replace it with measured site data.
