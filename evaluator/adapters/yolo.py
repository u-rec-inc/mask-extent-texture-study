"""Holdout 2: YOLO (Ultralytics)。Evaluator 内でのみ使用。

Ultralytics は原則 AGPL。内部評価アダプターに閉じ込め、
商用製品への組み込みは別途ライセンス判断とする。
"""

from __future__ import annotations

import numpy as np

from evaluator.adapters.base import Detection

# Ultralytics (COCO 80 クラス連番) → COCO カテゴリ ID (91 系) の標準マッピング
COCO80_TO_COCO91 = [
    1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 14, 15, 16, 17, 18, 19, 20, 21,
    22, 23, 24, 25, 27, 28, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42,
    43, 44, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61,
    62, 63, 64, 65, 67, 70, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 84,
    85, 86, 87, 88, 89, 90,
]


class YoloAdapter:
    name = "yolo26n"
    role = "holdout"

    def __init__(self, weights: str = "models/yolo26n.pt") -> None:
        self._weights = weights
        self._model = None

    def load(self) -> None:
        from ultralytics import YOLO

        self._model = YOLO(self._weights)

    def detect(self, images: list[np.ndarray]) -> list[list[Detection]]:
        assert self._model is not None
        out: list[list[Detection]] = []
        for result in self._model.predict(list(images), verbose=False):
            dets = []
            for b in result.boxes:
                cls80 = int(b.cls[0])
                label = COCO80_TO_COCO91[cls80] if cls80 < len(COCO80_TO_COCO91) else -1
                dets.append(Detection(
                    box=tuple(map(float, b.xyxy[0].cpu().numpy())),
                    score=float(b.conf[0]), label=label,
                ))
            out.append(dets)
        return out
