"""閾値感度分析: 検出率 vs 判定閾値の曲線。

レビュー指摘: 「閾値が 0.981/0.981/0.886 と高いため、閾値を変えた感度分析が欲しい」への対応。
固定閾値 1 点での結論が閾値選択に依存しないかを、閾値を掃引した検出率曲線で確認する。
評価器と同じ IoU 閾値を用いる。DETR アダプターが score < 0.5 の候補を返さない
ため、比較可能な掃引範囲は 0.50 以上に限定する。

対象: clean / camo / optimized (代表シード) の dev 合成画像。
optimized のシード平均は取らず代表 1 シード (曲線は条件間の形状比較が目的)。

使い方:
  python sweep/threshold_sensitivity.py --dataset coco_person_v2 --opt-run R-0016
  python sweep/threshold_sensitivity.py --dataset coco_person_v1xl --opt-run R-0036

出力: sweep/figures/threshold_sensitivity_<dataset>.png と
      sweep/threshold_sensitivity_<dataset>.json (曲線データ)
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import yaml
from PIL import Image

from datasets import loader
from evaluator.metrics.detection import iou
from evaluator.run_eval import _enabled_detectors

REPO = Path(__file__).resolve().parents[1]
THRESHOLDS = [round(t, 2) for t in np.arange(0.50, 1.00, 0.05)]


def max_person_scores(
    cond_dir: Path,
    ann: list[dict],
    detectors,
    iou_threshold: float,
) -> dict:
    """画像ごとの GT マッチ最大 person スコア {model: [scores]}。"""
    person_items = [a for a in ann if not a["background_only"]]
    images = [np.asarray(Image.open(cond_dir / f"{a['id']}.png").convert("RGB")) for a in person_items]
    out = {}
    for det in detectors:
        det.load()
        dets = det.detect(images)
        scores = []
        for a, ds in zip(person_items, dets):
            persons = [
                d for d in ds
                if d.label == 1 and iou(d.box, a["person_box"]) >= iou_threshold
            ]
            scores.append(max((d.score for d in persons), default=0.0))
        out[det.name] = scores
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--opt-run", required=True)
    ap.add_argument("--split", default="dev")
    args = ap.parse_args()

    manifest = loader.load_manifest(REPO / "datasets/manifests" / f"{args.dataset}.yaml")
    ann = json.loads((REPO / manifest["data_root"] / f"annotations_{args.split}.json").read_text())["images"]
    detectors, cfg = _enabled_detectors()
    threshold_record = json.loads(
        (REPO / "evaluator" / "calibration_thresholds.json").read_text()
    )
    calibrated = {
        model: values["threshold"]
        for model, values in threshold_record["models"].items()
    }

    conds = {
        "clean": REPO / "datasets" / args.dataset / "composites/clean" / args.split,
        "camo": REPO / "datasets" / args.dataset / "composites/camo" / args.split,
        "optimized": REPO / "runs" / args.opt_run / "composites/optimized" / args.split,
    }
    scores = {
        name: max_person_scores(d, ann, detectors, cfg["iou_threshold"])
        for name, d in conds.items()
    }

    thr_list = sorted(set(THRESHOLDS + list(calibrated.values())))
    curves = {}
    for model in scores["clean"]:
        curves[model] = {}
        for cond, sc in scores.items():
            s = np.array(sc[model])
            curves[model][cond] = [float((s >= t).mean()) for t in thr_list]

    out_json = REPO / "sweep" / f"threshold_sensitivity_{args.dataset}.json"
    out_json.write_text(json.dumps(
        {"dataset": args.dataset, "opt_run": args.opt_run, "split": args.split,
         "thresholds": thr_list, "calibrated": calibrated,
         "iou_threshold": cfg["iou_threshold"], "curves": curves}, indent=2))
    print(f"[wrote] {out_json}")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 3, figsize=(13, 3.6), sharey=True)
    styles = {"clean": "k--", "camo": "tab:blue", "optimized": "tab:red"}
    for ax, (model, cl) in zip(axes, curves.items()):
        for cond, style in styles.items():
            ax.plot(thr_list, cl[cond], style, label=cond, lw=1.5)
        ax.axvline(calibrated[model], color="gray", lw=0.8, ls=":")
        ax.set_title(model.replace("_resnet50_fpn_v2", "").replace("_resnet_50", ""))
        ax.set_xlabel("detection threshold")
        ax.set_ylim(0, 1.02)
    axes[0].set_ylabel("detection rate (dev)")
    axes[-1].legend(loc="lower left", fontsize=8)
    fig.suptitle(f"threshold sensitivity: {args.dataset}")
    fig.tight_layout()
    out_png = REPO / "sweep" / "figures" / f"threshold_sensitivity_{args.dataset}.png"
    fig.savefig(out_png, dpi=150)
    print(f"[wrote] {out_png}")


if __name__ == "__main__":
    main()
