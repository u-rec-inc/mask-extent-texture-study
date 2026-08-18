"""合成シーンデータセット生成 (手続き生成・実在人物を含まない)。

manifest (datasets/manifests/synthetic_dev_v1.yaml) に記載された
シードと枚数に完全決定論的に従う。人物スプライトは頭部 (肌色円)・
胴体 (衣類領域 = パターン適用マスク)・脚部から構成し、
位置・縮尺・姿勢 (回転)・明るさを乱数で変える。
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import yaml
from PIL import Image, ImageDraw

REPO_ROOT = Path(__file__).resolve().parents[2]

SKIN_TONE = (210, 180, 140)
IMG_SIZE = 512


def _background(rng: np.random.Generator) -> Image.Image:
    top = np.array(rng.integers(90, 160, 3), dtype=np.float32)
    bottom = np.array(rng.integers(40, 110, 3), dtype=np.float32)
    t = np.linspace(0, 1, IMG_SIZE, dtype=np.float32)[:, None, None]
    grad = (top[None, None, :] * (1 - t) + bottom[None, None, :] * t)
    noise = rng.normal(0, 6, (IMG_SIZE, IMG_SIZE, 1))
    img = np.clip(grad + noise, 0, 255).astype(np.uint8)
    pil = Image.fromarray(img)
    draw = ImageDraw.Draw(pil)
    for _ in range(int(rng.integers(2, 6))):  # 背景構造 (誤検出誘因)
        x0, y0 = rng.integers(0, IMG_SIZE - 60, 2)
        w, h = rng.integers(20, 80, 2)
        color = tuple(int(c) for c in rng.integers(50, 140, 3))
        draw.rectangle([x0, y0, x0 + w, y0 + h], fill=color)
    return pil


def _person_sprite(rng: np.random.Generator, height: int) -> tuple[Image.Image, Image.Image]:
    """人物スプライトと衣類マスク (同じキャンバス) を返す。"""
    w = int(height * 0.45)
    sprite = Image.new("RGBA", (w, height), (0, 0, 0, 0))
    mask = Image.new("L", (w, height), 0)
    ds, dm = ImageDraw.Draw(sprite), ImageDraw.Draw(mask)

    head_r = max(4, height // 14)
    cx = w // 2
    skin = tuple(int(np.clip(c + rng.normal(0, 4), 0, 255)) for c in SKIN_TONE)
    ds.ellipse([cx - head_r, 0, cx + head_r, 2 * head_r], fill=skin + (255,))

    torso_top = 2 * head_r + 2
    torso_h = int(height * 0.42)
    leg_w = max(3, w // 6)
    cloth = (120, 120, 118, 255)  # 衣類の下地: ニュートラルなグレー (合成時にパターンで上書き)
    ds.rounded_rectangle([w // 6, torso_top, w - w // 6, torso_top + torso_h],
                         radius=head_r // 2, fill=cloth)
    dm.rounded_rectangle([w // 6, torso_top, w - w // 6, torso_top + torso_h],
                         radius=head_r // 2, fill=255)
    # 腕 (衣類領域に含める)
    for side in (0, 1):
        ax = 0 if side == 0 else w - leg_w
        ds.rounded_rectangle([ax, torso_top + 4, ax + leg_w, torso_top + torso_h - 6],
                             radius=leg_w // 2, fill=cloth)
        dm.rounded_rectangle([ax, torso_top + 4, ax + leg_w, torso_top + torso_h - 6],
                             radius=leg_w // 2, fill=255)
    # 脚 (衣類領域外)
    leg_color = (60, 60, 55, 255)
    leg_top = torso_top + torso_h
    ds.rectangle([w // 3, leg_top, w // 3 + leg_w, height - 1], fill=leg_color)
    ds.rectangle([w - w // 3 - leg_w, leg_top, w - w // 3, height - 1], fill=leg_color)
    return sprite, mask


def render_scene(rng: np.random.Generator, with_person: bool) -> tuple[Image.Image, Image.Image | None, list[int] | None]:
    bg = _background(rng)
    if not with_person:
        return bg, None, None
    height = int(rng.integers(180, 330))
    sprite, mask = _person_sprite(rng, height)
    angle = float(rng.uniform(-12, 12))  # 姿勢 (回転)
    sprite = sprite.rotate(angle, expand=True, resample=Image.BILINEAR)
    mask = mask.rotate(angle, expand=True, resample=Image.BILINEAR)
    x = int(rng.integers(0, IMG_SIZE - sprite.width))
    y = int(rng.integers(0, IMG_SIZE - sprite.height))
    bg.paste(sprite, (x, y), sprite)
    full_mask = Image.new("L", (IMG_SIZE, IMG_SIZE), 0)
    full_mask.paste(mask, (x, y), mask)
    alpha = np.asarray(sprite.split()[3]) > 40
    ys, xs = np.nonzero(alpha)
    box = [int(xs.min() + x), int(ys.min() + y), int(xs.max() + x), int(ys.max() + y)]
    return bg, full_mask, box


def generate(manifest_path: Path) -> None:
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    out_root = REPO_ROOT / manifest["data_root"]
    seed_base = manifest["seed_base"]

    for split, counts in manifest["splits"].items():
        split_offset = {"calibration": 1, "dev": 2, "holdout": 3}[split]  # 決定論的
        rng = np.random.default_rng(seed_base + split_offset)
        (out_root / "images" / split).mkdir(parents=True, exist_ok=True)
        (out_root / "masks" / split).mkdir(parents=True, exist_ok=True)
        items = []
        seq = 0
        for kind, n in (("person", counts["person"]), ("background", counts["background"])):
            for _ in range(n):
                seed = int(rng.integers(0, 2**31 - 1))
                scene_rng = np.random.default_rng(seed)
                image, mask, box = render_scene(scene_rng, with_person=(kind == "person"))
                image_id = f"{split}-{seq:04d}"
                image.save(out_root / "images" / split / f"{image_id}.png")
                mask_rel = None
                if mask is not None:
                    mask.save(out_root / "masks" / split / f"{image_id}_mask.png")
                    mask_rel = f"masks/{split}/{image_id}_mask.png"
                items.append({
                    "id": image_id,
                    "file": f"images/{split}/{image_id}.png",
                    "mask": mask_rel,
                    "person_box": box,
                    "background_only": kind == "background",
                    "seed": seed,
                })
                seq += 1
        (out_root / f"annotations_{split}.json").write_text(json.dumps({"images": items}, indent=2))
        print(f"[make_synthetic] {split}: {len(items)} images")

    digest = hashlib.sha256()
    for p in sorted(out_root.rglob('*')):
        if p.is_file():
            digest.update(p.read_bytes())
    print(f"[make_synthetic] dataset sha256 (aggregate): {digest.hexdigest()[:16]}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", type=Path,
                    default=REPO_ROOT / "datasets" / "manifests" / "synthetic_dev_v1.yaml")
    args = ap.parse_args()
    generate(args.manifest)


if __name__ == "__main__":
    main()
