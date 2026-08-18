"""低範囲での最適化差に関する事後sample-size分析とpaired要約。

背景: v1 (実効被覆率 0.196) dev では optimized が yolo26n を camo 比で僅かに
下回るが、n=32の名目paired bootstrap区間は0を含んだ。
v1xl (dev 132) での再測定に対応するため、データセットと optimized ランを
引数で指定できるようにした。

手法 (evaluator は参照のみ、変更なし):
  - evaluator のアダプター・固定閾値・evaluate_image をそのまま使い、
    camo / optimized (各シード) の画像ごとの検出可否を再計算
  - paired 差 (camo_i - optimized_i ∈ [-1,1]) の名目95%ブートストラップ区間。
    optimized が複数シードある場合は画像ごとにシード平均してから差を取る
    (primary) のに加え、シード個別の CI も併記する
  - 観測差を代入した正規近似の事後必要sample数 n = (z_a+z_b)^2 σ² / d² とMDE。
    seed抽出の不確実性と多重比較は扱わず、前向き検出力設計とはみなさない

使い方:
  python sweep/power_analysis.py --dataset coco_person_v1xl \
      --opt-runs R-0036,R-0037,R-0038 --out sweep/power_analysis_v1xl.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import yaml
from PIL import Image

from datasets import loader
from evaluator.metrics.detection import evaluate_image
from evaluator.run_eval import _enabled_detectors

REPO = Path(__file__).resolve().parents[1]
BOOT = 20000
RNG_SEED = 20260815

Z_A = 1.959964  # 両側 α=0.05
Z_B = 0.841621  # power 80%


def per_image_results(cond_dir: Path, ann: list[dict], detectors, thresholds, cfg) -> dict:
    """条件ディレクトリの人物画像ごとの検出可否を {model: {image_id: bool}} で返す。"""
    person_items = [a for a in ann if not a["background_only"]]
    images = [np.asarray(Image.open(cond_dir / f"{a['id']}.png").convert("RGB")) for a in person_items]
    out = {}
    for det in detectors:
        det.load()
        thr = thresholds["models"][det.name]["threshold"]
        dets = det.detect(images)
        out[det.name] = {
            a["id"]: evaluate_image(a["id"], d, a.get("person_box"), thr, cfg["iou_threshold"]).detected
            for a, d in zip(person_items, dets)
        }
    return out


def paired_stats(diffs: np.ndarray) -> dict:
    n = len(diffs)
    d = diffs.mean()
    sd = diffs.std(ddof=1)
    rng = np.random.default_rng(RNG_SEED)
    boots = rng.choice(diffs, size=(BOOT, n), replace=True).mean(axis=1)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    n_req = float((Z_A + Z_B) ** 2 * sd ** 2 / d ** 2) if abs(d) > 1e-12 else float("inf")
    mde = {int(nn): float((Z_A + Z_B) * sd / np.sqrt(nn) * 100) for nn in (32, 64, 128, 132, 256)}
    return {
        "n": n, "diff_mean_pt": float(d * 100), "diff_sd_pt": float(sd * 100),
        "ci95_pt": [float(lo * 100), float(hi * 100)],
        "n_required_power80": n_req, "mde_pt": mde,
    }


def diffs_for(camo: dict, opts: list[dict]) -> tuple[np.ndarray, list[np.ndarray]]:
    """camo − optimized の画像ペア差。複数シードは画像ごとに平均 (primary)。
    返り値: (シード平均の差, シード個別の差のリスト)"""
    ids = sorted(set(camo) & set.intersection(*(set(o) for o in opts)))
    c = np.array([float(camo[i]) for i in ids])
    per_seed = [np.array([float(o[i]) for i in ids]) for o in opts]
    mean_opt = np.mean(per_seed, axis=0)
    return c - mean_opt, [c - o for o in per_seed]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="coco_person_v1")
    ap.add_argument("--opt-runs", default="R-0012")
    ap.add_argument("--split", default="dev")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    opt_runs = args.opt_runs.split(",")
    charter = yaml.safe_load((REPO / "research_charter.yaml").read_text())
    thresholds = json.loads((REPO / charter["paths"]["calibration_thresholds"]).read_text())
    manifest = loader.load_manifest(REPO / "datasets/manifests" / f"{args.dataset}.yaml")
    ann = json.loads((REPO / manifest["data_root"] / f"annotations_{args.split}.json").read_text())["images"]
    detectors, cfg = _enabled_detectors()

    camo = per_image_results(REPO / "datasets" / args.dataset / "composites/camo" / args.split,
                             ann, detectors, thresholds, cfg)
    opts = [per_image_results(REPO / "runs" / r / "composites/optimized" / args.split,
                              ann, detectors, thresholds, cfg)
            for r in opt_runs]

    result = {"dataset": args.dataset, "split": args.split, "optimized_runs": opt_runs, "models": {}}
    for m in camo:
        mean_diff, per_seed_diffs = diffs_for(camo[m], [o[m] for o in opts])
        result["models"][m] = {
            "seed_mean": paired_stats(mean_diff),
            "per_seed": {r: paired_stats(d) for r, d in zip(opt_runs, per_seed_diffs)},
        }

    out = Path(args.out) if args.out else REPO / "sweep" / "power_analysis.json"
    out.write_text(json.dumps(result, indent=2))
    print(f"[wrote] {out}")
    for m, s in result["models"].items():
        sm = s["seed_mean"]
        print(f"{m}: diff={sm['diff_mean_pt']:+.1f}pt CI95=[{sm['ci95_pt'][0]:+.1f},{sm['ci95_pt'][1]:+.1f}] "
              f"n={sm['n']} n_req={sm['n_required_power80']:.0f}")


if __name__ == "__main__":
    main()
