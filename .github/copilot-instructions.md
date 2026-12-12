# GitHub Copilot Custom Instructions — UtaraGrid Power (UGP) Simulator

## Project Context
`ugp-scada-sim` is an independent educational microgrid & SCADA digital-twin simulator for a fictional Independent Power Utility (**UtaraGrid Power / UGP**), inspired by high-tech industrial park IPU operations in northern Malaysia.

## Strict Engineering & Ethical Guardrails
1. **No Confidential Data Claims:** Never claim real utility impedance, proprietary SCADA tags, or confidential Bulk Supply Agreement (BSA) MW figures. Label all synthetic parameters explicitly as `[ASSUMPTION]`.
2. **Grid Standards & Units:** Nominal frequency is **50.00 Hz**. All equations and variable names must use explicit SI units (e.g., `power_mw`, `reactive_mvar`, `voltage_pu`, `freq_hz`, `rocof_hz_s`, `inertia_h_s`, `duration_ms`).
3. **Architecture 1A (Python Source of Truth + TS Client-Side):**
   - `/engine` (Python 3.11+, NumPy/SciPy) is the authoritative physics engine verified via `/tests` (`pytest`).
   - `/web` (Next.js, TypeScript, Tailwind CSS) mirrors the physics engine deterministically and must match Python `golden_vectors.json` within `1e-4` tolerance.
4. **Deterministic Simulation:** All stochastic or scenario runs must accept an explicit integer `seed` so outputs are 100% reproducible.
5. **High-Performance HMI (ISA-101):** For `/web`, keep SCADA UI 2D, high-contrast dark theme, color-coded by voltage level (132 kV / 33 kV / 11 kV), reserving bright red/amber strictly for alarms and SEMI F47 violations.
6. **Testing Rule:** Every new physics function in `/engine` requires corresponding unit tests in `/tests` covering steady-state balance and boundary conditions.
