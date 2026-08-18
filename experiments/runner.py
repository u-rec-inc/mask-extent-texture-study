"""Experiment Runner: パターン候補の生成とデジタル合成。

Policy Gate を通過した plan のみがここに到達する想定だが、
Runner 自身も許可リスト照合を行う (多層防御)。
出力は run ディレクトリ (または対照条件キャッシュ) のみ。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
from pathlib import Path

import numpy as np
import yaml
from PIL import Image

from datasets import loader
from experiments.compositor.compose import apply_pattern
from experiments.generator.base import GenContext, Generator
from governance.charter import load_charter

REPO_ROOT = Path(__file__).resolve().parents[1]

GENERATOR_REGISTRY: dict[str, str] = {
    "solid": "experiments.generator.solid:SolidGenerator",
    "camo": "experiments.generator.standard_camo:StandardCamoGenerator",
    "random": "experiments.generator.random_pattern:RandomPatternGenerator",
    "optimized": "experiments.generator.optimized:OptimizedGenerator",
}


def _load_generator(name: str) -> Generator:
    if name not in GENERATOR_REGISTRY:
        raise ValueError(f"generator {name!r} is not in the registry")
    module_path, cls = GENERATOR_REGISTRY[name].split(":")
    import importlib

    return getattr(importlib.import_module(module_path), cls)()


def run_condition(
    condition: str,
    generator_params: dict,
    individuals: int,
    seeds: list[int],
    out_dir: Path,
    charter: dict,
    split: str,
    composites_dir: Path | None = None,
) -> dict:
    config = yaml.safe_load((REPO_ROOT / "experiments" / "configs" / "default.yaml").read_text())
    manifest = loader.load_manifest(REPO_ROOT / charter["paths"]["dataset_manifest"])
    scenes = loader.load_split(manifest, split)
    person_scenes = [s for s in scenes if not s.background_only]

    seed_base = charter["random_seed_base"]
    ctx = GenContext(
        palette=[tuple(c) for c in config["palette"]],
        tile_size=config["tile_size"],
        scenes=person_scenes,
        seed_base=seed_base,
    )
    gen = _load_generator(condition)

    patterns_dir = out_dir / "patterns"
    if composites_dir is None:
        composites_dir = out_dir / "composites" / condition / split
    patterns_dir.mkdir(parents=True, exist_ok=True)
    composites_dir.mkdir(parents=True, exist_ok=True)

    # legacy individual IDごとのpattern生成（人物IDではなく循環pattern slot）
    patterns = []
    for ind in range(individuals):
        for s in seeds:
            seed = seed_base + s * 1000 + ind
            spec = gen.generate(ind, seed, generator_params, ctx)
            Image.fromarray(spec.tile).save(patterns_dir / f"{condition}_ind{ind}_seed{s}.png")
            patterns.append(spec)
            if len(seeds) > 1:
                break  # 合成には代表シードのみ使用 (複数シードは再現性評価用)

    # 合成: 同一画像・同一位置に全条件で同一パラメータを適用
    jitter_off = config["composite"]["jitter_seed_offset"]
    for i, scene in enumerate(person_scenes):
        ind = i % individuals
        rng = np.random.default_rng(seed_base + jitter_off + i)  # 条件間で同一
        brightness = float(rng.uniform(0.9, 1.1))
        scale = float(rng.uniform(0.9, 1.3))
        composite = apply_pattern(scene.image, scene.clothing_mask, patterns[ind].tile,
                                  brightness=brightness, scale=scale)
        Image.fromarray(composite).save(composites_dir / f"{scene.image_id}.png")
    # 背景のみ画像はそのままコピー (誤検出評価用)
    for scene in scenes:
        if scene.background_only:
            Image.fromarray(scene.image).save(composites_dir / f"{scene.image_id}.png")

    return {
        "condition": condition,
        "split": split,
        "individuals": individuals,
        "seeds": seeds,
        "n_composites": len(list(composites_dir.glob('*.png'))),
    }


def _environment_info() -> dict:
    info = {"python": platform.python_version(), "platform": platform.platform()}
    try:
        import torch
        info["torch"] = torch.__version__
        info["cuda_available"] = torch.cuda.is_available()
        if torch.cuda.is_available():
            info["gpu"] = torch.cuda.get_device_name(0)
    except ImportError:
        info["torch"] = None
    try:
        import torchvision
        info["torchvision"] = torchvision.__version__
    except ImportError:
        info["torchvision"] = None
    return info


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    charter = load_charter()
    plan = json.loads(args.plan.read_text(encoding="utf-8"))
    exp = plan["experiment"]

    summary = run_condition(
        condition=exp["condition"] if exp["condition"] != "optimized" else "optimized",
        generator_params=exp["generator_params"],
        individuals=exp["individuals"],
        seeds=exp["seeds"],
        out_dir=args.out,
        charter=charter,
        split=exp["split"],
    )

    manifest = loader.load_manifest(REPO_ROOT / charter["paths"]["dataset_manifest"])
    (args.out / "environment.json").write_text(json.dumps(_environment_info(), indent=2))
    (args.out / "data_manifest.json").write_text(json.dumps(
        {"dataset_id": manifest["dataset_id"], "files": loader.file_hashes(manifest)}, indent=2))
    (args.out / "seeds.json").write_text(json.dumps(
        {"seed_base": charter["random_seed_base"], "plan_seeds": exp["seeds"]}, indent=2))
    (args.out / "run_summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
