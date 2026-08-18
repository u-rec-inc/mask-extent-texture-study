"""対照条件 1: 無地服。"""

from __future__ import annotations

import numpy as np

from experiments.generator.base import GenContext, PatternSpec


class SolidGenerator:
    name = "solid"

    def generate(self, individual_id: int, seed: int, params: dict, ctx: GenContext) -> PatternSpec:
        color = ctx.palette[0]
        tile = np.full((ctx.tile_size, ctx.tile_size, 3), color, dtype=np.uint8)
        return PatternSpec(individual_id=individual_id, tile=tile,
                           meta={"condition": "solid", "color": list(color)})
