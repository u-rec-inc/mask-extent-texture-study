"""Surrogate: Faster R-CNN ResNet50-FPN v2 (torchvision, バージョン固定)。"""

from __future__ import annotations

import numpy as np

from evaluator.adapters.base import Detection


class FasterRCNNAdapter:
    name = "fasterrcnn_resnet50_fpn_v2"
    role = "surrogate"

    def __init__(self) -> None:
        self._model = None
        self._device = "cpu"

    def load(self) -> None:
        import torch
        import torchvision

        weights = torchvision.models.detection.FasterRCNN_ResNet50_FPN_V2_Weights.COCO_V1
        self._device = "cuda" if torch.cuda.is_available() else "cpu"
        self._model = torchvision.models.detection.fasterrcnn_resnet50_fpn_v2(weights=weights)
        self._model.eval().to(self._device)

    def detect(self, images: list[np.ndarray]) -> list[list[Detection]]:
        import torch

        assert self._model is not None, "call load() first"
        out: list[list[Detection]] = []
        with torch.no_grad():
            for img in images:
                t = torch.tensor(img.astype(np.float32) / 255.0, device=self._device).permute(2, 0, 1)
                pred = self._model([t])[0]
                dets = [
                    Detection(box=tuple(map(float, b)), score=float(s), label=int(l))
                    for b, s, l in zip(
                        pred["boxes"].cpu().numpy(), pred["scores"].cpu().numpy(),
                        pred["labels"].cpu().numpy())
                ]
                out.append(dets)
        return out
