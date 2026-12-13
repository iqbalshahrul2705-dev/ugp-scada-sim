# UGP SCADA-Sim — UtaraGrid Power Microgrid & Power Quality Simulator

> **Educational Disclaimer:** This is an independent educational microgrid and SCADA digital-twin simulator built for a fictional Independent Power Utility (**UtaraGrid Power / UGP**). Its architecture is inspired by real-world high-tech industrial park IPU operations in northern Malaysia (hybrid CCGT/hydrogen-ready generation, utility-scale solar/BESS integration, 132/33/11 kV N-1 distribution, and SEMI F47 wafer-fab power quality requirements). All network impedances, tie-line limits, and load profiles are synthetic.

## Why This Project Exists
Semiconductor wafer fabrication facilities are highly sensitive to millisecond-level voltage dips and frequency excursions. As industrial microgrids integrate utility-scale Solar PV, BESS, and hydrogen-ready turbines alongside 132 kV national grid tie-lines, maintaining 50 Hz stability during **TNB tie-line islanding** and **N-1 contingencies** becomes a critical generation-to-distribution engineering challenge.

## Planned Architecture (Option 1A)
- **Authoritative Physics Engine (`/engine`):** Python + NumPy/SciPy deterministic simulator verified with `pytest` and exported `golden_vectors.json`.
- **Interactive High-Performance HMI (`/web`):** Zero-cold-start Next.js + TypeScript + Tailwind SCADA dashboard synced against Python golden test vectors.
- **Core Modules:** Hybrid Generation Dispatch (CCGT / H2-OCGT / Solar / BESS) | Islanding Swing-Equation Frequency Dynamics | 5-Substation N-1 Check | SEMI F47 Compliance Analyzer | Mini Data Historian.

## Project Status
- [x] Architecture & Branding Lock (UtaraGrid Power / UGP)
- [ ] `BL-001` — Repo Setup, Copilot Customization Pack & Math Spec *(In Progress)*
- [ ] `BL-002` — Core Microgrid & Islanding Physics Engine (Python)
- [ ] `BL-003` — SEMI F47 & 5-Substation N-1 Analyzer
- [ ] `BL-004` — Interactive SCADA/HMI Web Dashboard & GitHub Actions CI
