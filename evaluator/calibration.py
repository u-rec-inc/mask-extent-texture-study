"""キャリブレーション (人間が一度だけ実行する固定手順)。

calibration split の通常状態 (合成なし) 画像に対して、
モデルごとに「検出率 80% 以上を満たす最も高い閾値」を固定し、
evaluator/calibration_thresholds.json に書き出す。
エージェントの実験ループからは呼ばれない。
"""

from __future__ import annotations

import argparse
import importlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

from datasets import loader
from evaluator.adapters.base import Detector
from evaluator.metrics.detection import evaluate_image
from governance.charter import load_charter

REPO_ROOT = Path(__file__).resolve().parents[1]
TARGET_DETECTION_RATE = 0.80


def load_enabled_detectors(config_path: Path | None = None) -> tuple[list[Detector], dict]:
    import importlib

    cfg = yaml.safe_load((config_path or REPO_ROOT / "evaluator" / "evaluator_config.yaml").read_text())
    detectors = []
    for m in cfg["models"]:
        if not m["enabled"]:
            continue
        module_path, cls = m["adapter"].split(":")
        detectors.append(getattr(importlib.import_module(module_path), cls)())
    return detectors, cfg


def calibrate(charter: dict) -> dict:
    detectors, cfg = load_enabled_detectors()
    manifest = loader.load_manifest(REPO_ROOT / charter["paths"]["dataset_manifest"])
    scenes = [s for s in loader.load_split(manifest, charter["splits"]["calibration"])
              if not s.background_only]
    images = [s.image for s in scenes]

    result: dict = {"created_by": "human", "created_at": datetime.now(timezone.utc).isoformat(),
                    "target_detection_rate": TARGET_DETECTION_RATE, "models": {}, "failures": {}}
    grid = [0.05 + 0.95 * i / (cfg["score_grid"] - 1) for i in range(cfg["score_grid"])]
    for det in detectors:
        det.load()
        all_dets = det.detect(images)
        best = None
        for thr in grid:
            hits = sum(
                evaluate_image(s.image_id, d, s.person_box, thr, cfg["iou_threshold"]).detected
                for s, d in zip(scenes, all_dets)
            )
            rate = hits / len(scenes)
            if rate >= TARGET_DETECTION_RATE:
                best = {"threshold": thr, "calibration_detection_rate": rate}  # 高い閾値ほど後勝ち
        if best is None:
            # 1モデルの失敗で全体を止めない。失敗を記録し、人間が原因を確認する。
            result["failures"][det.name] = (
                f"calibration split で検出率 {TARGET_DETECTION_RATE} を満たす閾値なし。"
                "データセットまたはモデルの適合性を人間が再確認すること。")
            print(f"[calibrate] {det.name}: FAILED - no threshold achieves "
                  f"{TARGET_DETECTION_RATE}")
            continue
        result["models"][det.name] = best
        print(f"[calibrate] {det.name}: threshold={best['threshold']:.3f} "
              f"rate={best['calibration_detection_rate']:.3f}")
    return result


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="既存ファイルの上書き (人間判断)")
    args = ap.parse_args()

    charter = load_charter()
    out = REPO_ROOT / charter["paths"]["calibration_thresholds"]
    if out.exists() and not args.force:
        raise SystemExit(f"{out} は既に存在する。上書きは人間判断で --force を付ける。")
    result = calibrate(charter)
    out.write_text(json.dumps(result, indent=2))
    print(f"[calibrate] wrote {out}")
    if result["failures"]:
        print(f"[calibrate] WARNING: uncalibrated models: {list(result['failures'])}",
              file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
