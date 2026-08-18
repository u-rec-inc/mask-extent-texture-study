"""Load the research charter, with an explicit environment override.

`UREC_CHARTER` lets tests and reproduction runs use a generated charter copy
without mutating the protected, tracked `research_charter.yaml`.
"""

from __future__ import annotations

import os
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]


def charter_path(explicit: Path | None = None) -> Path:
    if explicit is not None:
        return explicit
    configured = os.environ.get("UREC_CHARTER")
    return Path(configured) if configured else REPO_ROOT / "research_charter.yaml"


def load_charter(explicit: Path | None = None) -> dict:
    path = charter_path(explicit)
    if not path.is_file():
        raise FileNotFoundError(f"research charter not found: {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"research charter must be a mapping: {path}")
    return data
