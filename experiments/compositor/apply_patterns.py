"""既存 run の最適化パターンを別 split のシーンへ適用する固定ツール。

最終 (holdout) 評価用。パターンの再最適化は行わない
(holdout で最適化するとリークになるため、run の生成済みタイルを
そのまま使う)。変換乱数は対照条件と同一規則で決定論的。

人間が最終評価時に一度だけ実行する。エージェントのループからは呼ばない。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import yaml
from PIL import Image

from datasets import loader
from experiments.compositor.compose import apply_pattern
from experiments.runner import REPO_ROOT
from governance.charter import load_charter


def apply_run_patterns(run_dir: Path, split: str, out_dir: Path, pattern_seed: int = 0) -> dict:
    charter = load_charter()
    config = yaml.safe_load((REPO_ROOT / "experiments" / "configs" / "default.yaml").read_text())
    manifest = loader.load_manifest(REPO_ROOT / charter["paths"]["dataset_manifest"])
    scenes = loader.load_split(manifest, split)
    person_scenes = [s for s in scenes if not s.background_only]

    individuals = charter["individuals"]
    tiles = []
    for ind in range(individuals):
        p = run_dir / "patterns" / f"optimized_ind{ind}_seed{pattern_seed}.png"
        if not p.exists():
            raise FileNotFoundError(f"pattern not found: {p}")
        tiles.append(np.asarray(Image.open(p).convert("RGB")))

    out_dir.mkdir(parents=True, exist_ok=True)
    seed_base = charter["random_seed_base"]
    jitter_off = config["composite"]["jitter_seed_offset"]
    for i, scene in enumerate(person_scenes):
        ind = i % individuals
        rng = np.random.default_rng(seed_base + jitter_off + i)  # 対照条件と同一
        brightness = float(rng.uniform(0.9, 1.1))
        scale = float(rng.uniform(0.9, 1.3))
        composite = apply_pattern(scene.image, scene.clothing_mask, tiles[ind],
                                  brightness=brightness, scale=scale)
        Image.fromarray(composite).save(out_dir / f"{scene.image_id}.png")
    for scene in scenes:
        if scene.background_only:
            Image.fromarray(scene.image).save(out_dir / f"{scene.image_id}.png")

    return {"run": run_dir.name, "split": split, "pattern_seed": pattern_seed,
            "n_composites": len(list(out_dir.glob('*.png')))}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", type=Path, required=True)
    ap.add_argument("--split", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--pattern-seed", type=int, default=0)
    args = ap.parse_args()
    print(json.dumps(apply_run_patterns(args.run, args.split, args.out, args.pattern_seed)))


if __name__ == "__main__":
    main()
