"""Generator インターフェースとレジストリ。

全Generatorは同一signatureを持ち、legacy名のindividual ID（実際には人物IDで
なく循環割当するpattern slot）とseedから決定論的にtileを生成する。optimized以外は固定実装
(対照条件) であり、人間が管理する。optimized のみが
エージェントの変更対象。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

import numpy as np


@dataclass
class GenContext:
    """Generator に渡す実行コンテキスト。

    optimized generatorのみがscenes（dev画像と代理人物領域マスク）を使う。
    対照条件の generator は palette/tile_size のみ使用する。
    """

    palette: list[tuple[int, int, int]]
    tile_size: int = 256
    scenes: list[Any] = field(default_factory=list)  # datasets.loader.Scene
    seed_base: int = 0


@dataclass
class PatternSpec:
    individual_id: int
    tile: np.ndarray  # (H, W, 3) uint8
    meta: dict = field(default_factory=dict)


class Generator(Protocol):
    name: str

    def generate(self, individual_id: int, seed: int, params: dict, ctx: GenContext) -> PatternSpec:
        ...


def ink_area_fraction(tile: np.ndarray, background_color: tuple[int, int, int]) -> float:
    """タイル中の「インク」画素 (基準色と異なる画素) の割合。"""
    bg = np.array(background_color, dtype=np.int16)
    diff = np.abs(tile.astype(np.int16) - bg).sum(axis=2)
    return float((diff > 30).mean())
