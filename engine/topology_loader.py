from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def extract_assumption_value(node: Any, key: str = "value") -> float | int | str | bool:
    """Extract a scalar or nested `value` field from a topology schema node."""
    if isinstance(node, dict) and key in node:
        return node[key]
    if isinstance(node, (int, float, str, bool)):
        return node
    raise ValueError(f"Cannot extract '{key}' from node: {node!r}")


def load_topology(path: str | Path = "docs/topology.json") -> dict[str, Any]:
    """Load and validate the synthetic UGP microgrid topology JSON."""
    topology_path = Path(path)
    with topology_path.open("r", encoding="utf-8") as handle:
        data: dict[str, Any] = json.load(handle)

    required_keys = {
        "nominal_frequency_hz",
        "generation_assets",
        "substations",
        "swing_model",
        "semi_f47",
        "ufls",
    }
    missing = required_keys - set(data.keys())
    if missing:
        raise KeyError(f"Missing required topology keys: {sorted(missing)}")

    return data


def get_seed(topology: dict[str, Any]) -> int:
    """Return deterministic simulation seed (defaults to 42)."""
    return int(topology.get("default_seed", 42))