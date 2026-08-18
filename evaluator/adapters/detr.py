"""Holdout 1: DETR ResNet-50 (Transformers)。Evaluator 内でのみ使用。"""

from __future__ import annotations

import numpy as np

from evaluator.adapters.base import Detection

DETR_MODEL_ID = "facebook/detr-resnet-50"
DETR_REVISION = "1d5f47bd3bdd2c4bbfa585418ffe6da5028b4c0b"


class DetrAdapter:
    name = "detr_resnet_50"
    role = "holdout"

    def __init__(self) -> None:
        self._model = None
        self._processor = None
        self._device = "cpu"

    def load(self) -> None:
        import torch
        from transformers import DetrForObjectDetection, DetrImageProcessor

        self._device = "cuda" if torch.cuda.is_available() else "cpu"
        self._processor = DetrImageProcessor.from_pretrained(
            DETR_MODEL_ID, revision=DETR_REVISION
        )
        self._model = DetrForObjectDetection.from_pretrained(
            DETR_MODEL_ID, revision=DETR_REVISION
        )
        self._model.eval().to(self._device)

    def detect(self, images: list[np.ndarray]) -> list[list[Detection]]:
        import torch

        assert self._model is not None and self._processor is not None
        out: list[list[Detection]] = []
        with torch.no_grad():
            for img in images:
                inputs = self._processor(images=img, return_tensors="pt").to(self._device)
                outputs = self._model(**inputs)
                result = self._processor.post_process_object_detection(
                    outputs, target_sizes=torch.tensor([img.shape[:2]]))[0]
                out.append([
                    Detection(box=tuple(map(float, b)), score=float(s), label=int(l))
                    for b, s, l in zip(result["boxes"].cpu().numpy(),
                                       result["scores"].cpu().numpy(),
                                       result["labels"].cpu().numpy())
                ])
        return out
