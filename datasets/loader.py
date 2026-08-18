"""データセットローダ。許可リストにないデータはここで拒否する。"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import yaml
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[1]


class DataNotAllowed(Exception):
    pass


@dataclass
class Scene:
    image_id: str
    split: str
    image: np.ndarray            # (H, W, 3) uint8
    clothing_mask: np.ndarray    # (H, W) bool。歴史的フィールド名だが実体は代理人物領域マスク
    person_box: list[int] | None  # [x0, y0, x1, y1]、背景のみ画像では None
    background_only: bool
    seed: int


def check_allowlist(dataset_id: str) -> None:
    allow = yaml.safe_load((REPO_ROOT / "governance" / "data_allowlist.yaml").read_text(encoding="utf-8"))
    allowed_ids = {d["id"] for d in allow["datasets"]}
    if dataset_id not in allowed_ids:
        raise DataNotAllowed(f"dataset {dataset_id!r} is not in governance/data_allowlist.yaml")


def load_manifest(manifest_path: Path) -> dict:
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    check_allowlist(manifest["dataset_id"])
    return manifest


def load_split(manifest: dict, split: str) -> list[Scene]:
    root = REPO_ROOT / manifest["data_root"]
    ann = json.loads((root / f"annotations_{split}.json").read_text(encoding="utf-8"))
    scenes: list[Scene] = []
    for item in ann["images"]:
        image = np.asarray(Image.open(root / item["file"]).convert("RGB"))
        mask = np.asarray(Image.open(root / item["mask"]).convert("L")) > 127 if item["mask"] else np.zeros(image.shape[:2], dtype=bool)
        scenes.append(Scene(
            image_id=item["id"], split=split, image=image, clothing_mask=mask,
            person_box=item.get("person_box"), background_only=item["background_only"],
            seed=item["seed"],
        ))
    return scenes


def file_hashes(manifest: dict) -> dict[str, str]:
    root = REPO_ROOT / manifest["data_root"]
    out: dict[str, str] = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            out[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out
