"""閾値感度解析が固定評価器と同じマッチ条件を使うことを確認する。"""

from __future__ import annotations

import numpy as np
from PIL import Image

from evaluator.adapters.base import Detection
from sweep.threshold_sensitivity import max_person_scores


class _Detector:
    name = "fake"

    def load(self) -> None:
        pass

    def detect(self, images: list[np.ndarray]) -> list[list[Detection]]:
        assert len(images) == 1
        # GT (0, 0, 10, 10) に対する IoU は 0.36。
        return [[Detection(box=(0, 0, 6, 6), score=0.9, label=1)]]


def test_max_person_scores_uses_requested_iou_threshold(tmp_path):
    Image.new("RGB", (12, 12)).save(tmp_path / "sample.png")
    ann = [{"id": "sample", "background_only": False,
            "person_box": [0, 0, 10, 10]}]

    loose = max_person_scores(tmp_path, ann, [_Detector()], iou_threshold=0.3)
    fixed = max_person_scores(tmp_path, ann, [_Detector()], iou_threshold=0.5)

    assert loose["fake"] == [0.9]
    assert fixed["fake"] == [0.0]
