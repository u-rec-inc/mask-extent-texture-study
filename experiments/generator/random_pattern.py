"""対照条件 3: 同色・同面積のランダム模様 (固定実装・人間管理)。

通常迷彩と同一パレット・ほぼ同一のインク面積率を持つが、
構造を持たない量子化ノイズ。「最適化構造」そのものの寄与を
分離するための対照。
"""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageFilter

from experiments.generator.base import GenContext, PatternSpec, ink_area_fraction
from experiments.generator.standard_camo import StandardCamoGenerator


class RandomPatternGenerator:
    name = "random"

    def generate(self, individual_id: int, seed: int, params: dict, ctx: GenContext) -> PatternSpec:
        rng = np.random.default_rng(seed)
        size = ctx.tile_size

        # 基準となる迷彩タイルからインク面積率を取得
        camo = StandardCamoGenerator().generate(individual_id, seed, params, ctx).tile
        target_ink = ink_area_fraction(camo, ctx.palette[0])

        # パレット量子化ノイズを、インク面積率が一致するまで調整
        noise = rng.random((size, size))
        threshold = 1.0 - target_ink
        mask = noise > threshold
        tile = np.full((size, size, 3), ctx.palette[0], dtype=np.uint8)
        colors = np.array(ctx.palette[1:], dtype=np.uint8)
        chosen = colors[rng.integers(0, len(colors), size=int(mask.sum()))]
        tile[mask] = chosen
        # pixel-scaleの高周波を減らす平滑化。印刷可能性を保証する処理ではない。
        tile = np.asarray(Image.fromarray(tile).filter(ImageFilter.GaussianBlur(radius=1)))

        return PatternSpec(individual_id=individual_id, tile=tile,
                           meta={"condition": "random", "target_ink_fraction": target_ink})
