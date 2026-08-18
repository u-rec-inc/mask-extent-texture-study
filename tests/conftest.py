"""テスト共通: ミニマムな plan ファクトリと一時データセット。"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def valid_plan() -> dict:
    return {
        "hypothesis_id": "H-001",
        "parent_run_id": None,
        "change_summary": "baseline optimized trial",
        "files_to_modify": ["experiments/generator/optimized.py"],
        "expected_metric": "surrogate_detection_drop",
        "falsification_rule": "drop < 5 points",
        "estimated_gpu_minutes": 30,
        "risk_class": "controlled_rgb",
        "experiment": {
            "condition": "optimized",
            "generator": "optimized",
            "generator_params": {"steps": 5},
            "individuals": 5,
            "split": "dev",
            "seeds": [0],
        },
    }
