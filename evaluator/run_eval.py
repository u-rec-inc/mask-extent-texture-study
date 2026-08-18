"""固定 Evaluator の評価エントリポイント。

run ディレクトリ内の合成画像 (conditions/<cond>/<split>) を
有効化済みモデルで評価し、metrics.json を書き出す。
このコードは protected path にあり、エージェントは変更できない。
閾値は calibration_thresholds.json (人間が固定) のみを使う。
"""

from __future__ import annotations

import argparse
import importlib
import json
from pathlib import Path

import numpy as np
import yaml
from PIL import Image

from datasets import loader
from evaluator.metrics.detection import aggregate, evaluate_image
from governance.charter import load_charter

REPO_ROOT = Path(__file__).resolve().parents[1]


def _enabled_detectors() -> tuple[list, dict]:
    cfg = yaml.safe_load((REPO_ROOT / "evaluator" / "evaluator_config.yaml").read_text())
    detectors = []
    for m in cfg["models"]:
        if not m["enabled"]:
            continue
        module_path, cls = m["adapter"].split(":")
        detectors.append(getattr(importlib.import_module(module_path), cls)())
    return detectors, cfg


def evaluate_dir(
    images_dir: Path,
    split_annotations: list[dict],
    thresholds: dict,
    cfg: dict,
    detectors: list,
    individuals: int,
) -> dict:
    """1条件ディレクトリを全モデルで評価する。"""
    person_items = [a for a in split_annotations if not a["background_only"]]
    bg_items = [a for a in split_annotations if a["background_only"]]
    # legacy individual番号は、人物同定ではなく列挙順をpattern slotへ循環割当する値。
    ordered = person_items + bg_items

    images = [np.asarray(Image.open(images_dir / f"{a['id']}.png").convert("RGB")) for a in ordered]
    out: dict = {"models": {}}
    for det in detectors:
        det.load()
        if det.name not in thresholds["models"]:
            out["models"][det.name] = {"error": "not_calibrated",
                                       "detail": thresholds.get("failures", {}).get(det.name, "")}
            continue
        all_dets = det.detect(images)
        thr = thresholds["models"][det.name]["threshold"]
        results, per_ind = [], {}
        for i, (ann, dets) in enumerate(zip(ordered, all_dets)):
            r = evaluate_image(ann["id"], dets, ann.get("person_box"), thr, cfg["iou_threshold"])
            results.append(r)
            if not ann["background_only"]:
                per_ind.setdefault(str(i % individuals), []).append(r)
        per_ind_metrics = {
            ind: aggregate(rs, thr) for ind, rs in sorted(per_ind.items())
        }
        out["models"][det.name] = aggregate(results, thr, per_individual=per_ind_metrics)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", type=Path, required=True, help="run ディレクトリ")
    ap.add_argument("--split", required=True)
    ap.add_argument("--composites", type=Path, default=None,
                    help="指定時は run ではなく対照条件キャッシュを評価 (人間用)")
    args = ap.parse_args()

    charter = load_charter()
    thr_path = REPO_ROOT / charter["paths"]["calibration_thresholds"]
    if not thr_path.exists():
        raise SystemExit("calibration_thresholds.json がありません。人間が evaluator.calibration を実行してください。")
    thresholds = json.loads(thr_path.read_text())

    manifest = loader.load_manifest(REPO_ROOT / charter["paths"]["dataset_manifest"])
    ann = json.loads(
        (REPO_ROOT / manifest["data_root"] / f"annotations_{args.split}.json").read_text())["images"]
    detectors, cfg = _enabled_detectors()

    run_dir = args.run
    if args.composites is not None:
        conditions_dirs = {p.parent.name: p for p in Path(args.composites).glob(f"*/{args.split}")}
    else:
        conditions_dirs = {p.parent.name: p
                           for p in (run_dir / "composites").glob(f"*/{args.split}")}
    if not conditions_dirs:
        raise SystemExit(f"composites が見つかりません: {run_dir / 'composites'}")

    metrics: dict = {"run_id": run_dir.name, "split": args.split, "conditions": {}}
    for cond, cdir in sorted(conditions_dirs.items()):
        metrics["conditions"][cond] = evaluate_dir(
            cdir, ann, thresholds, cfg, detectors, charter["individuals"])
        print(f"[eval] {cond}: " + json.dumps(
            {m: (round(b["detection_rate"], 3) if "detection_rate" in b else b.get("error"))
             for m, b in metrics["conditions"][cond]["models"].items()}))

    out_path = run_dir / "metrics.json"
    out_path.write_text(json.dumps(metrics, indent=2))
    print(f"[eval] wrote {out_path}")


if __name__ == "__main__":
    main()
