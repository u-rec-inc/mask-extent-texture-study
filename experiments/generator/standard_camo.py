"""対照条件 2: 通常の軍服風迷彩 (固定実装・人間管理)。

パレットからブロブ状の迷彩を生成する。ink 面積率は
random 条件と揃えるための基準値として manifest に記録される。
"""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from experiments.generator.base import GenContext, PatternSpec


class StandardCamoGenerator:
    name = "camo"

    def generate(self, individual_id: int, seed: int, params: dict, ctx: GenContext) -> PatternSpec:
        rng = np.random.default_rng(seed)
        size = ctx.tile_size
        img = Image.new("RGB", (size, size), ctx.palette[0])
        draw = ImageDraw.Draw(img)
        n_blobs = int(params.get("n_blobs", 28))
        for i in range(n_blobs):
            color = tuple(ctx.palette[1 + int(rng.integers(0, len(ctx.palette) - 1))])
            cx, cy = rng.integers(0, size, 2)
            rx, ry = rng.integers(size // 16, size // 5, 2)
            angle = float(rng.uniform(0, np.pi))
            # 回転楕円の近似: 多角形
            t = np.linspace(0, 2 * np.pi, 12)
            xs = cx + rx * np.cos(t) * np.cos(angle) - ry * np.sin(t) * np.sin(angle)
            ys = cy + rx * np.cos(t) * np.sin(angle) + ry * np.sin(t) * np.cos(angle)
            draw.polygon(list(zip(xs, ys)), fill=color)
        img = img.filter(ImageFilter.GaussianBlur(radius=2))
        tile = np.asarray(img, dtype=np.uint8)
        return PatternSpec(individual_id=individual_id, tile=tile,
                           meta={"condition": "camo", "n_blobs": n_blobs})
