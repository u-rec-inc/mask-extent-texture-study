"""COCO person データセット構築ツール (人間承認済みデータの固定手順)。

COCO val2017 から「十分大きい人物が1人以上写る画像」を選び、
最大人物のbboxとsegmentationから代理人物領域マスクを生成して、
synthetic_dev_v1と同じオンディスク形式で保存する。

代理マスクの定義:
  人物bboxの相対矩形 (既定: x: 20-80%, y: 18-55%) と人物segmentationの
  交差。segmentationが無い場合は相対矩形のみ。
  相対矩形はマニフェストの mask_rect で版ごとに固定する
  (v1: 小さい矩形 / v2: 大きい矩形)。これは衣服segmentationではない。

このツールは人間が一度だけ実行する。エージェントの実験ループからは
呼ばれない。COCO 画像のライセンスは各 Flickr 由来 (研究利用)。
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
RAW = REPO_ROOT / "datasets" / "coco_raw"

PERSON_CATEGORY = 1
MIN_AREA = 40000          # 部分躯体 (手・顔のアップ) を除くため大きめに
MIN_W, MIN_H = 80, 300
MIN_ASPECT = 1.8          # 立位の全身〜半身のみ (h/w)
DEFAULT_MASK_RECT = (0.20, 0.18, 0.80, 0.55)  # (x0, y0, x1, y1) 人物bbox相対


def _proxy_person_mask(
    ann: dict, img_w: int, img_h: int, rect_rel=DEFAULT_MASK_RECT
) -> np.ndarray:
    x, y, w, h = ann["bbox"]
    tx0, ty0, tx1, ty1 = rect_rel
    rect = [x + tx0 * w, y + ty0 * h, x + tx1 * w, y + ty1 * h]
    mask = Image.new("L", (img_w, img_h), 0)
    draw = ImageDraw.Draw(mask)
    segs = [s for s in ann.get("segmentation", []) if isinstance(s, list) and len(s) >= 6]
    if segs:
        for seg in segs:
            draw.polygon(seg, fill=255)
        full = np.asarray(mask, dtype=bool)
        rect_mask = np.zeros((img_h, img_w), dtype=bool)
        rx0, ry0, rx1, ry1 = [int(v) for v in rect]
        rect_mask[ry0:ry1, rx0:rx1] = True
        return full & rect_mask
    out = np.zeros((img_h, img_w), dtype=bool)
    out[int(rect[1]):int(rect[3]), int(rect[0]):int(rect[2])] = True
    return out


def build(manifest_path: Path) -> None:
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    out_root = REPO_ROOT / manifest["data_root"]
    seed = manifest["seed_base"]
    mask_rect = tuple(manifest.get("mask_rect", DEFAULT_MASK_RECT))

    anns = json.loads((RAW / "annotations" / "instances_val2017.json").read_text())
    by_image: dict[int, list[dict]] = {}
    for a in anns["annotations"]:
        if a["category_id"] == PERSON_CATEGORY and not a.get("iscrowd"):
            by_image.setdefault(a["image_id"], []).append(a)
    img_meta = {im["id"]: im for im in anns["images"]}

    person_ids = [
        iid for iid, al in by_image.items()
        if (lambda a: a["area"] >= MIN_AREA
            and a["bbox"][2] >= MIN_W
            and a["bbox"][3] >= MIN_H
            and a["bbox"][2] > 0
            and a["bbox"][3] / a["bbox"][2] >= MIN_ASPECT)(max(al, key=lambda a: a["area"]))
    ]
    bg_ids = [im["id"] for im in anns["images"] if im["id"] not in by_image]

    rng = np.random.default_rng(seed)
    rng.shuffle(person_ids)
    rng.shuffle(bg_ids)

    cursor_p = cursor_b = 0
    for split, counts in manifest["splits"].items():
        (out_root / "images" / split).mkdir(parents=True, exist_ok=True)
        (out_root / "masks" / split).mkdir(parents=True, exist_ok=True)
        items = []
        seq = 0
        for kind, n in (("person", counts["person"]), ("background", counts["background"])):
            for _ in range(n):
                if kind == "person":
                    iid = person_ids[cursor_p]; cursor_p += 1
                    ann = max(by_image[iid], key=lambda a: a["area"])
                else:
                    iid = bg_ids[cursor_b]; cursor_b += 1
                    ann = None
                meta = img_meta[iid]
                image = Image.open(RAW / "val2017" / meta["file_name"]).convert("RGB")
                image_id = f"{split}-{seq:04d}"
                image.save(out_root / "images" / split / f"{image_id}.png")
                mask_rel = None
                box = None
                if ann is not None:
                    mask = _proxy_person_mask(ann, image.width, image.height, mask_rect)
                    Image.fromarray(mask.astype(np.uint8) * 255).save(
                        out_root / "masks" / split / f"{image_id}_mask.png")
                    mask_rel = f"masks/{split}/{image_id}_mask.png"
                    x, y, w, h = ann["bbox"]
                    box = [int(x), int(y), int(x + w), int(y + h)]
                items.append({
                    "id": image_id,
                    "file": f"images/{split}/{image_id}.png",
                    "mask": mask_rel,
                    "person_box": box,
                    "background_only": kind == "background",
                    "seed": iid,
                    "coco_image_id": iid,
                })
                seq += 1
        (out_root / f"annotations_{split}.json").write_text(json.dumps({"images": items}, indent=2))
        print(f"[make_coco_person] {split}: {len(items)} images")

    digest = hashlib.sha256()
    for p in sorted(out_root.rglob('*')):
        if p.is_file():
            digest.update(p.read_bytes())
    print(f"[make_coco_person] dataset sha256 (aggregate): {digest.hexdigest()[:16]}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", type=Path,
                    default=REPO_ROOT / "datasets" / "manifests" / "coco_person_v1.yaml")
    args = ap.parse_args()
    build(args.manifest)


if __name__ == "__main__":
    main()
