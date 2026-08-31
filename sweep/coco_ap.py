"""Standard COCO person bbox AP/AR for local composites.

This companion analysis is not tied to the calibrated high-score operating
point. It uses complete COCO person annotations for the selected source images
and counts every annotated person, rather than only the largest person used to
construct the proxy mask. Predictions and identifiers exist in memory only;
the JSON output contains aggregate metrics and provenance only.

The optional historical YOLO backend goes through the disabled external-
provider boundary in ``evaluator.adapters.yolo``. This module never imports a
provider SDK. Without a lawfully supplied provider and local verified weight,
selecting ``--models yolo`` fails explicitly.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import platform
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import numpy as np
import yaml
from PIL import Image

from evaluator.adapters.yolo import YoloAdapter


REPO = Path(__file__).resolve().parents[1]
RAW_ANNOTATIONS = REPO / "datasets/coco_raw/annotations/instances_val2017.json"
DETR_MODEL_ID = "facebook/detr-resnet-50"
DETR_REVISION = "1d5f47bd3bdd2c4bbfa585418ffe6da5028b4c0b"

COCO_STAT_NAMES = (
    "AP", "AP50", "AP75", "AP_small", "AP_medium", "AP_large",
    "AR_1", "AR_10", "AR_100", "AR_small", "AR_medium", "AR_large",
)
FORBIDDEN_OUTPUT_KEYS = {
    "predictions",
    "image_ids",
    "coco_image_id",
    "source_filenames",
    "per_image",
}


@dataclass(frozen=True)
class SelectedImage:
    local_id: str
    coco_image_id: int


class PersonBackend(Protocol):
    name: str

    def predict(self, images: list[np.ndarray], image_ids: list[int]) -> list[dict]: ...


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _optional_sha256(path: Path) -> str | None:
    return _sha256(path) if path.is_file() else None


def _package_version(name: str) -> str:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return "not-installed"


def _xyxy_to_xywh(box: list[float] | tuple[float, ...]) -> list[float]:
    x0, y0, x1, y1 = map(float, box)
    return [x0, y0, max(0.0, x1 - x0), max(0.0, y1 - y0)]


def _condition_spec(value: str) -> tuple[str, Path]:
    if "=" not in value:
        raise argparse.ArgumentTypeError("condition must be NAME=PATH")
    name, raw_path = value.split("=", 1)
    if not name or not raw_path:
        raise argparse.ArgumentTypeError("condition must be NAME=PATH")
    return name, Path(raw_path)


def _selected_images(
    dataset: str,
    split: str,
    exclude_first: int,
) -> tuple[list[SelectedImage], dict]:
    manifest_path = REPO / "datasets/manifests" / f"{dataset}.yaml"
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    annotation_path = REPO / manifest["data_root"] / f"annotations_{split}.json"
    items = [
        item
        for item in json.loads(annotation_path.read_text(encoding="utf-8"))["images"]
        if not item["background_only"]
    ]
    if exclude_first < 0 or exclude_first >= len(items):
        raise ValueError(f"exclude_first must be in [0, {len(items) - 1}]")
    selected = [
        SelectedImage(str(item["id"]), int(item["coco_image_id"]))
        for item in items[exclude_first:]
    ]
    return selected, manifest


def _filtered_ground_truth(raw: dict, selected: list[SelectedImage]) -> dict:
    image_ids = {item.coco_image_id for item in selected}
    return {
        "info": raw.get("info", {}),
        "licenses": raw.get("licenses", []),
        "images": [image for image in raw["images"] if int(image["id"]) in image_ids],
        "annotations": [
            annotation
            for annotation in raw["annotations"]
            if int(annotation["image_id"]) in image_ids
            and int(annotation["category_id"]) == 1
        ],
        "categories": [
            category for category in raw["categories"] if int(category["id"]) == 1
        ],
    }


def _load_images(
    condition_dir: Path,
    selected: list[SelectedImage],
) -> list[np.ndarray]:
    missing = [
        item.local_id
        for item in selected
        if not (condition_dir / f"{item.local_id}.png").is_file()
    ]
    if missing:
        raise FileNotFoundError(
            f"{condition_dir}: {len(missing)} selected composites are missing; "
            f"first={missing[0]}"
        )
    return [
        np.asarray(
            Image.open(condition_dir / f"{item.local_id}.png").convert("RGB")
        ).copy()
        for item in selected
    ]


class FasterRCNNBackend:
    name = "fasterrcnn_resnet50_fpn_v2"

    def __init__(self, device: str, batch_size: int) -> None:
        import torchvision

        self.device = device
        self.batch_size = batch_size
        weights = torchvision.models.detection.FasterRCNN_ResNet50_FPN_V2_Weights.COCO_V1
        self.model = torchvision.models.detection.fasterrcnn_resnet50_fpn_v2(
            weights=weights
        )
        self.model.roi_heads.score_thresh = 0.001
        self.model.roi_heads.detections_per_img = 300
        self.model.eval().to(device)

    def predict(self, images: list[np.ndarray], image_ids: list[int]) -> list[dict]:
        import torch

        predictions: list[dict] = []
        with torch.inference_mode():
            for start in range(0, len(images), self.batch_size):
                batch_np = images[start : start + self.batch_size]
                batch = [
                    torch.as_tensor(image, device=self.device)
                    .permute(2, 0, 1)
                    .float()
                    / 255.0
                    for image in batch_np
                ]
                outputs = self.model(batch)
                for image_id, output in zip(
                    image_ids[start : start + self.batch_size], outputs
                ):
                    for box, score, label in zip(
                        output["boxes"], output["scores"], output["labels"]
                    ):
                        if int(label) != 1:
                            continue
                        predictions.append(
                            {
                                "image_id": image_id,
                                "category_id": 1,
                                "bbox": _xyxy_to_xywh(box.detach().cpu().tolist()),
                                "score": float(score),
                            }
                        )
        return predictions


class DetrBackend:
    name = "detr_resnet_50"

    def __init__(self, device: str, batch_size: int) -> None:
        from transformers import DetrForObjectDetection, DetrImageProcessor

        self.device = device
        self.batch_size = batch_size
        self.processor = DetrImageProcessor.from_pretrained(
            DETR_MODEL_ID, revision=DETR_REVISION
        )
        self.model = DetrForObjectDetection.from_pretrained(
            DETR_MODEL_ID, revision=DETR_REVISION
        )
        self.model.eval().to(device)

    def predict(self, images: list[np.ndarray], image_ids: list[int]) -> list[dict]:
        import torch

        predictions: list[dict] = []
        with torch.inference_mode():
            for start in range(0, len(images), self.batch_size):
                batch = images[start : start + self.batch_size]
                inputs = self.processor(images=batch, return_tensors="pt").to(self.device)
                output = self.model(**inputs)
                sizes = torch.tensor(
                    [image.shape[:2] for image in batch], device=self.device
                )
                results = self.processor.post_process_object_detection(
                    output, threshold=0.0, target_sizes=sizes
                )
                for image_id, result in zip(
                    image_ids[start : start + self.batch_size], results
                ):
                    for box, score, label in zip(
                        result["boxes"], result["scores"], result["labels"]
                    ):
                        if int(label) != 1:
                            continue
                        predictions.append(
                            {
                                "image_id": image_id,
                                "category_id": 1,
                                "bbox": _xyxy_to_xywh(box.detach().cpu().tolist()),
                                "score": float(score),
                            }
                        )
        return predictions


class YoloBackend:
    """Historical backend routed exclusively through the external boundary."""

    name = "yolo26n"

    def __init__(self, device: str, batch_size: int) -> None:
        self.batch_size = batch_size
        self.adapter = YoloAdapter(
            str(REPO / "models/yolo26n.pt"),
            provider_options={
                "device": device,
                "score_floor": 0.001,
                "nms_iou": 0.7,
                "max_detections_per_image": 300,
            },
        )
        self.adapter.load()

    def predict(self, images: list[np.ndarray], image_ids: list[int]) -> list[dict]:
        predictions: list[dict] = []
        for start in range(0, len(images), self.batch_size):
            batches = self.adapter.detect(images[start : start + self.batch_size])
            for image_id, detections in zip(
                image_ids[start : start + self.batch_size], batches
            ):
                for detection in detections:
                    if detection.label != 1:
                        continue
                    predictions.append(
                        {
                            "image_id": image_id,
                            "category_id": 1,
                            "bbox": _xyxy_to_xywh(detection.box),
                            "score": detection.score,
                        }
                    )
        return predictions


def _evaluate_coco(ground_truth: dict, predictions: list[dict]) -> dict[str, float]:
    from pycocotools.coco import COCO
    from pycocotools.cocoeval import COCOeval

    coco_gt = COCO()
    coco_gt.dataset = ground_truth
    coco_gt.createIndex()
    if predictions:
        coco_dt = coco_gt.loadRes(predictions)
    else:
        coco_dt = COCO()
        coco_dt.dataset = {
            "images": ground_truth["images"],
            "categories": ground_truth["categories"],
            "annotations": [],
        }
        coco_dt.createIndex()
    evaluator = COCOeval(coco_gt, coco_dt, "bbox")
    evaluator.params.imgIds = sorted(image["id"] for image in ground_truth["images"])
    evaluator.params.catIds = [1]
    evaluator.evaluate()
    evaluator.accumulate()
    evaluator.summarize()
    return {
        name: float(value) for name, value in zip(COCO_STAT_NAMES, evaluator.stats)
    }


def _assert_aggregate_only(value: object, path: str = "$") -> None:
    """Reject accidental serialization of predictions or source identifiers."""

    if isinstance(value, dict):
        for key, nested in value.items():
            if str(key).lower() in FORBIDDEN_OUTPUT_KEYS:
                raise RuntimeError(f"non-aggregate output field is forbidden: {path}.{key}")
            _assert_aggregate_only(nested, f"{path}.{key}")
    elif isinstance(value, list):
        for index, nested in enumerate(value):
            _assert_aggregate_only(nested, f"{path}[{index}]")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--split", default="dev")
    parser.add_argument(
        "--condition", action="append", type=_condition_spec, required=True
    )
    parser.add_argument("--exclude-first", type=int, default=0)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument(
        "--models",
        nargs="+",
        choices=["fasterrcnn", "detr", "yolo"],
        default=["fasterrcnn", "detr"],
    )
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    if args.batch_size < 1:
        raise SystemExit("--batch-size must be positive")
    conditions = dict(args.condition)
    if len(conditions) != len(args.condition):
        raise SystemExit("condition names must be unique")
    selected, _manifest = _selected_images(
        args.dataset, args.split, args.exclude_first
    )
    raw = json.loads(RAW_ANNOTATIONS.read_text(encoding="utf-8"))
    ground_truth = _filtered_ground_truth(raw, selected)
    image_ids = [item.coco_image_id for item in selected]

    import torch

    device = "cuda" if torch.cuda.is_available() else "cpu"
    constructors = {
        "fasterrcnn": FasterRCNNBackend,
        "detr": DetrBackend,
        "yolo": YoloBackend,
    }
    result: dict = {
        "schema_version": 1,
        "dataset": args.dataset,
        "split": args.split,
        "excluded_optimization_prefix": args.exclude_first,
        "n_selected_images": len(selected),
        "n_person_annotations": len(ground_truth["annotations"]),
        "scope": "COCO bbox AP/AR for every annotated person in selected source images",
        "output_policy": "aggregate only; no predictions, image IDs, filenames, or per-image results",
        "prediction_policy": {
            "fasterrcnn_score_floor": 0.001,
            "detr_score_floor": 0.0,
            "external_yolo_score_floor_requested": 0.001,
            "external_yolo_nms_iou_requested": 0.7,
            "prediction_cap_per_image": 300,
            "coco_max_detections": [1, 10, 100],
        },
        "environment": {
            "python": platform.python_version(),
            "torch": torch.__version__,
            "device": device,
            "raw_annotations_sha256": _sha256(RAW_ANNOTATIONS),
            "analysis_script_sha256": _sha256(Path(__file__)),
            "package_versions": {
                name: _package_version(name)
                for name in (
                    "numpy",
                    "pillow",
                    "pycocotools",
                    "torchvision",
                    "transformers",
                )
            },
        },
        "model_provenance": {
            "fasterrcnn": "torchvision FasterRCNN_ResNet50_FPN_V2_Weights.COCO_V1",
            "detr": {"model_id": DETR_MODEL_ID, "revision": DETR_REVISION},
            "yolo": {
                "provider": "external boundary; implementation not distributed",
                "weights": "models/yolo26n.pt",
                "weights_sha256": _optional_sha256(REPO / "models/yolo26n.pt"),
            },
        },
        "conditions": {},
    }

    for model_key in args.models:
        backend = constructors[model_key](device, args.batch_size)
        for condition_name, condition_path in conditions.items():
            path = condition_path if condition_path.is_absolute() else REPO / condition_path
            images = _load_images(path, selected)
            predictions = backend.predict(images, image_ids)
            metrics = _evaluate_coco(ground_truth, predictions)
            result["conditions"].setdefault(condition_name, {})[backend.name] = metrics
            print(
                f"[coco-ap] {condition_name}/{backend.name}: "
                f"AP={metrics['AP']:.4f} AR100={metrics['AR_100']:.4f}"
            )
        del backend
        if device == "cuda":
            torch.cuda.empty_cache()

    _assert_aggregate_only(result)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"[wrote] {args.out}")


if __name__ == "__main__":
    main()
