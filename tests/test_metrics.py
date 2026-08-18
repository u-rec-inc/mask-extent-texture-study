"""検出指標の数値テスト。"""

from __future__ import annotations

from evaluator.adapters.base import Detection
from evaluator.metrics.detection import aggregate, evaluate_image, iou


def test_iou_basics():
    assert iou((0, 0, 10, 10), (0, 0, 10, 10)) == 1.0
    assert iou((0, 0, 10, 10), (20, 20, 30, 30)) == 0.0
    assert abs(iou((0, 0, 10, 10), (5, 5, 15, 15)) - 25 / 175) < 1e-9


def test_evaluate_image_detection():
    gt = [10, 10, 50, 50]
    dets = [Detection(box=(12, 12, 48, 48), score=0.9, label=1)]
    r = evaluate_image("img1", dets, gt, threshold=0.5)
    assert r.detected and r.max_person_score == 0.9
    r2 = evaluate_image("img1", dets, gt, threshold=0.95)
    assert not r2.detected and r2.max_person_score == 0.9  # 信頼度は閾値非依存


def test_wrong_label_ignored():
    dets = [Detection(box=(12, 12, 48, 48), score=0.9, label=7)]
    r = evaluate_image("img1", dets, [10, 10, 50, 50], threshold=0.5)
    assert not r.detected and r.max_person_score == 0.0


def test_background_fp():
    dets = [Detection(box=(0, 0, 5, 5), score=0.8, label=1)]
    r = evaluate_image("bg1", dets, None, threshold=0.5)
    assert r.is_background and r.background_fp


def test_aggregate_rates():
    rs = [
        evaluate_image("a", [Detection((0, 0, 9, 9), 0.9, 1)], [0, 0, 10, 10], 0.5),
        evaluate_image("b", [], [0, 0, 10, 10], 0.5),
        evaluate_image("bg", [Detection((0, 0, 3, 3), 0.9, 1)], None, 0.5),
    ]
    m = aggregate(rs, threshold=0.5)
    assert m["detection_rate"] == 0.5
    assert m["n_person_images"] == 2
    assert m["background_fp_rate"] == 1.0
