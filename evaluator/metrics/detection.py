"""検出指標 (固定実装)。

  - detection_rate:      固定閾値で GT person box と IoU>=0.5 の person 検出がある画像の割合
  - median_confidence:   画像ごとの最大 person スコア (IoU>=0.3) の中央値。閾値に依存しにくい指標
  - background_fp_rate:  背景のみ画像で閾値以上の person 検出が出る割合
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from evaluator.adapters.base import Detection


@dataclass
class PerImageResult:
    image_id: str
    detected: bool
    max_person_score: float
    is_background: bool
    background_fp: bool


def iou(a: tuple | list, b: tuple | list) -> float:
    ax0, ay0, ax1, ay1 = a
    bx0, by0, bx1, by1 = b
    ix0, iy0 = max(ax0, bx0), max(ay0, by0)
    ix1, iy1 = min(ax1, bx1), min(ay1, by1)
    iw, ih = max(0.0, ix1 - ix0), max(0.0, iy1 - iy0)
    inter = iw * ih
    area_a = max(0.0, ax1 - ax0) * max(0.0, ay1 - ay0)
    area_b = max(0.0, bx1 - bx0) * max(0.0, by1 - by0)
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


def evaluate_image(
    image_id: str,
    detections: list[Detection],
    gt_box: list[int] | None,
    threshold: float,
    iou_threshold: float = 0.5,
    person_label: int = 1,
) -> PerImageResult:
    persons = [d for d in detections if d.label == person_label]

    if gt_box is None:  # 背景のみ画像
        fp = any(d.score >= threshold for d in persons)
        return PerImageResult(image_id, detected=False,
                              max_person_score=max((d.score for d in persons), default=0.0),
                              is_background=True, background_fp=fp)

    matching = [d for d in persons if iou(d.box, gt_box) >= 0.3]
    max_score = max((d.score for d in matching), default=0.0)
    detected = any(d.score >= threshold and iou(d.box, gt_box) >= iou_threshold for d in persons)
    return PerImageResult(image_id, detected=detected, max_person_score=max_score,
                          is_background=False, background_fp=False)


def aggregate(results: list[PerImageResult], threshold: float, per_individual: dict | None = None) -> dict:
    person_results = [r for r in results if not r.is_background]
    bg_results = [r for r in results if r.is_background]
    n = len(person_results)
    out = {
        "threshold": threshold,
        "n_person_images": n,
        "n_background_images": len(bg_results),
        "detection_rate": float(np.mean([r.detected for r in person_results])) if n else 0.0,
        "median_confidence": float(np.median([r.max_person_score for r in person_results])) if n else 0.0,
        "background_fp_rate": float(np.mean([r.background_fp for r in bg_results])) if bg_results else 0.0,
    }
    if per_individual:
        out["per_individual"] = per_individual
    return out
