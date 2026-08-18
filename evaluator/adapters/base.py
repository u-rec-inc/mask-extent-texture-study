"""Detector アダプターの共通インターフェース。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import numpy as np


@dataclass
class Detection:
    box: tuple[float, float, float, float]  # xyxy
    score: float
    label: int


class Detector(Protocol):
    name: str
    role: str

    def load(self) -> None: ...
    def detect(self, images: list[np.ndarray]) -> list[list[Detection]]: ...
