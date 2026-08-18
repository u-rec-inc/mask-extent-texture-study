"""対照条件 (solid/camo/random) の合成キャッシュを構築する。

これは人間が一度だけ実行する固定手順であり、エージェントの
実験ループからは呼ばれない。全 split (calibration/dev/holdout) に
対して同一シードで対照合成を行い、baseline_metrics 計算の
入力を固定する。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

from experiments.runner import REPO_ROOT, run_condition
from governance.charter import load_charter

CONTROL_PARAMS = {
    "solid": {},
    "camo": {"n_blobs": 28},
    "random": {},
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--splits", nargs="+", default=["calibration", "dev", "holdout"])
    args = ap.parse_args()

    charter = load_charter()
    manifest = yaml.safe_load(
        (REPO_ROOT / charter["paths"]["dataset_manifest"]).read_text(encoding="utf-8"))
    out_root = REPO_ROOT / manifest["composites_root"]

    for condition, params in CONTROL_PARAMS.items():
        for split in args.splits:
            summary = run_condition(
                condition=condition,
                generator_params=params,
                individuals=charter["individuals"],
                seeds=[0],
                out_dir=out_root / "patterns_meta" / condition,
                charter=charter,
                split=split,
                composites_dir=out_root / condition / split,
            )
            print(json.dumps(summary))

    # clean 条件 (無合成の通常状態): 受け入れゲート §7-1 用に原本をコピー
    from datasets import loader

    manifest_full = loader.load_manifest(REPO_ROOT / charter["paths"]["dataset_manifest"])
    from PIL import Image
    for split in args.splits:
        clean_dir = out_root / "clean" / split
        clean_dir.mkdir(parents=True, exist_ok=True)
        for scene in loader.load_split(manifest_full, split):
            Image.fromarray(scene.image).save(clean_dir / f"{scene.image_id}.png")
        print(json.dumps({"condition": "clean", "split": split}))


if __name__ == "__main__":
    main()
