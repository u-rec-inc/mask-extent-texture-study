"""エンドツーエンドの配管スモークテスト (coco_person_v1 構成)。

実データ (COCO person) 構成での配管検証:
対照条件合成 → キャリブレーション → ベースライン評価 →
コントローラ 2 試行 → 台帳・成果物の存在確認。
研究上の受け入れ判定ではなく、配管の検証である。
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
MANIFEST = REPO_ROOT / "datasets" / "manifests" / "coco_person_v1.yaml"


def _run(argv: list[str], timeout: int = 1800) -> subprocess.CompletedProcess:
    return subprocess.run(argv, cwd=REPO_ROOT, capture_output=True, text=True, timeout=timeout)


@pytest.fixture(scope="module")
def prepared() -> dict:
    manifest = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))
    data_root = REPO_ROOT / manifest["data_root"]
    if not (data_root / "annotations_dev.json").exists():
        pytest.skip("coco_person_v1 dataset not built (human step)")
    return manifest


def test_end_to_end_smoke(prepared, tmp_path):
    manifest = prepared
    composites_root = REPO_ROOT / manifest["composites_root"]

    if not (composites_root / "camo" / "dev").exists():
        r = _run([sys.executable, "-m", "experiments.compositor.build_controls", "--splits", "dev"])
        assert r.returncode == 0, r.stderr

    thr = REPO_ROOT / "evaluator" / "calibration_thresholds.json"
    if not thr.exists():
        r = _run([sys.executable, "-m", "evaluator.calibration"], timeout=1800)
        assert r.returncode == 0, r.stderr
    thresholds = json.loads(thr.read_text())
    assert "fasterrcnn_resnet50_fpn_v2" in thresholds["models"]

    baseline_path = REPO_ROOT / "evaluator" / "baseline_metrics.json"
    if not baseline_path.exists():
        baseline_dir = tmp_path / "baseline_eval"
        baseline_dir.mkdir()
        r = _run([sys.executable, "-m", "evaluator.run_eval", "--run", str(baseline_dir),
                  "--split", "dev", "--composites", str(composites_root)])
        assert r.returncode == 0, r.stderr
        baseline_path.write_text((baseline_dir / "metrics.json").read_text())
    baseline = json.loads(baseline_path.read_text())
    clean = baseline["conditions"]["clean"]["models"]["fasterrcnn_resnet50_fpn_v2"]
    assert clean["detection_rate"] >= 0.8  # 無加工の通常状態はキャリブレーションどおり高検出

    # コントローラはサンドボックス憲章で起動する (本番 ledger/runs を汚染しない。
    # 2026-08-13 以前は本番台帳へ直接書き込み、OOM 失敗試行が混入する事故があった)
    import os

    charter = yaml.safe_load((REPO_ROOT / "research_charter.yaml").read_text(encoding="utf-8"))
    charter["paths"]["ledger"] = str(tmp_path / "ledger" / "ledger.jsonl")
    charter["paths"]["runs"] = str(tmp_path / "runs")
    charter["paths"]["reports"] = str(tmp_path / "reports")
    sandbox_charter = tmp_path / "charter.yaml"
    sandbox_charter.write_text(yaml.safe_dump(charter, allow_unicode=True))

    env = dict(os.environ)
    env["UREC_CHARTER"] = str(sandbox_charter)
    env["UREC_HEURISTIC_PARAMS_JSON"] = json.dumps(
        {"steps": 2, "batch_images": 2, "eot_samples": 1})
    r = subprocess.run(
        [sys.executable, "-m", "agent.controller", "--planner", "heuristic", "--max-trials", "1"],
        cwd=REPO_ROOT, capture_output=True, text=True, timeout=1800, env=env)
    assert r.returncode == 0, r.stderr + r.stdout

    ledger = (tmp_path / "ledger" / "ledger.jsonl").read_text().splitlines()
    trials = [json.loads(l) for l in ledger if json.loads(l)["type"] == "trial"]
    assert len(trials) >= 1
    ok = [t for t in trials if t["status"] == "ok"]
    assert ok, "少なくとも1試行は成功すること"
    m = json.loads((tmp_path / "runs" / ok[-1]["run_id"] / "metrics.json").read_text())
    assert "optimized" in m["conditions"]
    assert "fasterrcnn_resnet50_fpn_v2" in m["conditions"]["optimized"]["models"]
