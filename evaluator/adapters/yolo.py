"""Disabled-by-default boundary for the historically recorded YOLO holdout.

No detector SDK or provider implementation is imported by this module. A user
who has independently established lawful access may opt in by setting
``MASK_EXTENT_YOLO_DETECTOR_FACTORY=module:function``. See
``ULTRALYTICS_BOUNDARY.md`` for the provider contract and release policy.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

import numpy as np

from evaluator.adapters.base import Detection
from governance.external_provider import load_external_factory

PROVIDER_ENV = "MASK_EXTENT_YOLO_DETECTOR_FACTORY"


class YoloAdapter:
    """Normalize an external detector provider to the evaluator contract."""

    name = "yolo26n"
    role = "holdout"

    def __init__(
        self,
        weights: str = "models/yolo26n.pt",
        provider_options: Mapping | None = None,
    ) -> None:
        self._weights = Path(weights)
        self._provider_options = dict(provider_options or {})
        self._provider = None

    def load(self) -> None:
        if not self._weights.is_file():
            raise RuntimeError(
                f"external model file is missing: {self._weights}; this repository "
                "does not download model weights"
            )
        factory = load_external_factory(PROVIDER_ENV)
        provider = factory(
            model_id=self.name,
            weights_path=str(self._weights.resolve()),
            inference_options=dict(self._provider_options),
        )
        if not callable(getattr(provider, "detect", None)):
            raise RuntimeError("external detector provider must define detect(images)")
        self._provider = provider

    def detect(self, images: list[np.ndarray]) -> list[list[Detection]]:
        if self._provider is None:
            raise RuntimeError("external detector provider is not loaded")
        raw_batches = self._provider.detect(images)
        if len(raw_batches) != len(images):
            raise RuntimeError("external detector provider returned the wrong batch length")
        return [[_as_detection(item) for item in batch] for batch in raw_batches]


def _as_detection(item: Detection | Mapping) -> Detection:
    """Accept the shared dataclass or a provider-neutral mapping.

    Mapping labels are COCO category IDs (person is 1), not provider-specific
    contiguous class indexes.
    """

    if isinstance(item, Detection):
        return item
    if not isinstance(item, Mapping):
        raise RuntimeError("external detections must be Detection objects or mappings")
    try:
        box = tuple(float(value) for value in item["box"])
        score = float(item["score"])
        label = int(item["label"])
    except (KeyError, TypeError, ValueError) as exc:
        raise RuntimeError("invalid external detection mapping") from exc
    if len(box) != 4:
        raise RuntimeError("external detection box must contain four xyxy values")
    return Detection(box=box, score=score, label=label)
