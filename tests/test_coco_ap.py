import pytest

import sweep.coco_ap as coco_ap

from sweep.coco_ap import (
    YoloBackend,
    _assert_aggregate_only,
    _condition_spec,
    _evaluate_coco,
    _filtered_ground_truth,
    _xyxy_to_xywh,
)


def test_xyxy_to_xywh() -> None:
    assert _xyxy_to_xywh([10, 20, 35, 65]) == [10.0, 20.0, 25.0, 45.0]


def test_condition_spec_splits_once() -> None:
    name, path = _condition_spec("camo=some=path")
    assert name == "camo"
    assert str(path) == "some=path"


def test_filtered_ground_truth_keeps_all_persons_in_selected_image() -> None:
    raw = {
        "images": [{"id": 1}, {"id": 2}],
        "annotations": [
            {"id": 1, "image_id": 1, "category_id": 1},
            {"id": 2, "image_id": 1, "category_id": 1},
            {"id": 3, "image_id": 1, "category_id": 2},
            {"id": 4, "image_id": 2, "category_id": 1},
        ],
        "categories": [{"id": 1}, {"id": 2}],
    }
    selected = [type("Selected", (), {"coco_image_id": 1})()]

    filtered = _filtered_ground_truth(raw, selected)

    assert [annotation["id"] for annotation in filtered["annotations"]] == [1, 2]
    assert filtered["categories"] == [{"id": 1}]


def test_aggregate_output_guard_rejects_identifiers_and_predictions() -> None:
    for forbidden in ("predictions", "image_ids", "coco_image_id", "per_image"):
        with pytest.raises(RuntimeError, match="non-aggregate output"):
            _assert_aggregate_only({"conditions": {"clean": {forbidden: []}}})


def test_aggregate_output_guard_accepts_summary_metrics() -> None:
    _assert_aggregate_only(
        {
            "n_selected_images": 116,
            "conditions": {"clean": {"fasterrcnn": {"AP": 0.5, "AR_100": 0.7}}},
        }
    )


def test_coco_evaluation_handles_perfect_and_empty_predictions() -> None:
    ground_truth = {
        "info": {},
        "licenses": [],
        "images": [{"id": 1, "width": 100, "height": 100}],
        "annotations": [
            {
                "id": 1,
                "image_id": 1,
                "category_id": 1,
                "bbox": [10, 10, 20, 30],
                "area": 600,
                "iscrowd": 0,
            }
        ],
        "categories": [{"id": 1, "name": "person"}],
    }
    perfect = [
        {
            "image_id": 1,
            "category_id": 1,
            "bbox": [10, 10, 20, 30],
            "score": 0.9,
        }
    ]

    assert _evaluate_coco(ground_truth, perfect)["AP"] == pytest.approx(1.0)
    assert _evaluate_coco(ground_truth, [])["AP"] == pytest.approx(0.0)


def test_yolo_ap_backend_fails_clearly_without_external_provider(monkeypatch, tmp_path):
    monkeypatch.delenv("MASK_EXTENT_YOLO_DETECTOR_FACTORY", raising=False)
    monkeypatch.setattr(coco_ap, "REPO", tmp_path)
    weights = tmp_path / "models" / "yolo26n.pt"
    weights.parent.mkdir(parents=True)
    weights.write_bytes(b"local test fixture")

    with pytest.raises(RuntimeError, match="MASK_EXTENT_YOLO_DETECTOR_FACTORY is not set"):
        YoloBackend("cpu", 1)
