"""代理マスク範囲スイープの集計・可視化 (人間駆動フェーズの分析ツール)。

入力:
  - sweep/<level>_controls/metrics.json  (対照条件 clean/camo/random/solid)
  - runs/<run_id>/metrics.json           (optimized, dev)
  - evaluator/baseline_metrics.json      (v2 対照条件)
  - datasets/<dataset>/data              (ローカル生成したannotationとmask)
出力:
  - sweep/coverage_sweep.csv
  - sweep/figures/coverage_curve_<model>.png
  - stdout にサマリ表

使い方: python sweep/analyze.py
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]

# 実効マスク範囲 (dev 平均, bbox 面積比) は、利用者がローカル生成したCOCO由来
# annotationとmaskから毎回計測する。研究集計値はコードリポジトリに収録しない。
LEVELS = {  # level -> (dataset_id, controls_metrics, [optimized run ids])
    "v3": ("coco_person_v3", "sweep/v3_controls/metrics.json", ["R-0019", "R-0020", "R-0021"]),
    "v4": ("coco_person_v4", "sweep/v4_controls/metrics.json", ["R-0022", "R-0023", "R-0024"]),
    "v1": ("coco_person_v1", "sweep/v1_controls/metrics.json", ["R-0012", "R-0031", "R-0032"]),
    "v5": ("coco_person_v5", "sweep/v5_controls/metrics.json", ["R-0025", "R-0026", "R-0027"]),
    "v6": ("coco_person_v6", "sweep/v6_controls/metrics.json", ["R-0028", "R-0029", "R-0030"]),
    "v2": ("coco_person_v2", "evaluator/baseline_metrics.json", ["R-0016", "R-0017", "R-0018"]),
}
MODELS = ["fasterrcnn_resnet50_fpn_v2", "detr_resnet_50", "yolo26n"]
CONDITIONS = ["clean", "camo", "random", "solid"]


def measure_coverage(dataset_id: str, split: str = "dev") -> float:
    """Return proxy-mask extent measured from locally generated data."""
    data = REPO / "datasets" / dataset_id / "data"
    ann_path = data / f"annotations_{split}.json"
    if not ann_path.is_file():
        raise FileNotFoundError(
            f"local dataset is not built: {ann_path}; see REPRODUCIBILITY.md"
        )

    from PIL import Image

    ann = json.loads(ann_path.read_text(encoding="utf-8"))["images"]
    covs = []
    for a in ann:
        if a["background_only"]:
            continue
        m = np.asarray(Image.open(data / a["mask"])) > 0
        x0, y0, x1, y1 = a["person_box"]
        covs.append(m.sum() / ((x1 - x0) * (y1 - y0)))
    if not covs:
        raise RuntimeError(f"no foreground records in {ann_path}")
    return float(np.mean(covs))


def _rates(metrics: dict, condition: str) -> dict:
    out = {}
    for m in MODELS:
        mm = metrics["conditions"].get(condition, {}).get("models", {}).get(m, {})
        out[m] = mm.get("detection_rate")
    return out


def main() -> None:
    rows = []
    measured = {}
    for level, (ds, ctrl_path, runs) in sorted(LEVELS.items(),
                                               key=lambda kv: measure_coverage(kv[1][0])):
        cov = measure_coverage(ds)
        measured[level] = cov
        print(f"[coverage] {level} ({ds}): {cov:.4f}")
        ctrl_file = REPO / ctrl_path
        if not ctrl_file.exists():
            print(f"[skip] {level}: {ctrl_path} なし")
            continue
        ctrl = json.loads(ctrl_file.read_text())
        for cond in CONDITIONS:
            rates = _rates(ctrl, cond)
            for m in MODELS:
                if rates[m] is not None:
                    rows.append({"level": level, "coverage": cov, "condition": cond,
                                 "model": m, "seed": "", "detection_rate": rates[m]})
        opt_rates = {m: [] for m in MODELS}
        for r in runs:
            mf = REPO / "runs" / r / "metrics.json"
            if not mf.exists():
                print(f"[warn] {level}: {r}/metrics.json なし")
                continue
            opt = json.loads(mf.read_text())
            for m in MODELS:
                v = _rates(opt, "optimized")[m]
                if v is not None:
                    opt_rates[m].append(v)
                    rows.append({"level": level, "coverage": cov, "condition": "optimized",
                                 "model": m, "seed": r, "detection_rate": v})
        # サマリ行 (3 シード平均)
        for m in MODELS:
            if opt_rates[m]:
                rows.append({"level": level, "coverage": cov, "condition": "optimized_mean",
                             "model": m, "seed": "", "detection_rate": float(np.mean(opt_rates[m]))})

    out_csv = REPO / "sweep" / "coverage_sweep.csv"
    with out_csv.open("w", newline="") as f:
        w = csv.DictWriter(
            f,
            fieldnames=["level", "coverage", "condition", "model", "seed", "detection_rate"],
            lineterminator="\n",
        )
        w.writeheader()
        w.writerows(rows)
    print(f"[wrote] {out_csv}")

    # 可視化
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig_dir = REPO / "sweep" / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    style = {"clean": ("k--", "o"), "camo": ("g-", "s"), "random": ("c-", "^"),
             "solid": ("m-", "d"), "optimized_mean": ("r-", "*")}
    labels = {"clean": "clean (no pattern)", "camo": "synthetic multi-blob camo", "random": "random",
              "solid": "solid", "optimized_mean": "adversarial-optimized (3-seed mean)"}
    for m in MODELS:
        plt.figure(figsize=(7, 4.5))
        for cond in ["clean", "camo", "random", "solid", "optimized_mean"]:
            pts = sorted([(r["coverage"], r["detection_rate"]) for r in rows
                          if r["condition"] == cond and r["model"] == m])
            if not pts:
                continue
            ls, mk = style[cond]
            plt.plot([p[0] for p in pts], [p[1] for p in pts], ls, marker=mk,
                     label=labels[cond], linewidth=2 if cond in ("camo", "optimized_mean") else 1)
        # optimized の個別シードを薄く
        pts = [(r["coverage"], r["detection_rate"]) for r in rows
               if r["condition"] == "optimized" and r["model"] == m]
        if pts:
            plt.scatter([p[0] for p in pts], [p[1] for p in pts], c="r", alpha=0.25, s=12)
        plt.xlabel("effective mask extent (mask area / bbox area)")
        plt.ylabel("detection rate (dev, fixed threshold)")
        plt.title(f"proxy-mask extent sweep: {m}")
        plt.ylim(-0.02, 1.02)
        plt.grid(alpha=0.3)
        plt.legend(fontsize=8)
        plt.tight_layout()
        out = fig_dir / f"coverage_curve_{m}.png"
        plt.savefig(out, dpi=150)
        plt.close()
        print(f"[wrote] {out}")

    # サマリ: camo vs optimized_mean の差 (ポイント)
    print("\n=== camo 比の検出率低下 (pt, 正=optimized が強い) ===")
    for m in MODELS:
        print(f"[{m}]")
        for level in sorted(LEVELS, key=lambda name: measured[name]):
            cov = measured[level]
            camo = [r for r in rows if r["level"] == level and r["condition"] == "camo" and r["model"] == m]
            opt = [r for r in rows if r["level"] == level and r["condition"] == "optimized_mean" and r["model"] == m]
            if camo and opt:
                d = (camo[0]["detection_rate"] - opt[0]["detection_rate"]) * 100
                print(f"  cov={cov:.3f} ({level}): {d:+.1f} pt")


if __name__ == "__main__":
    main()
