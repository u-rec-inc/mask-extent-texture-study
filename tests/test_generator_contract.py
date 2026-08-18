"""Generator 契約テスト: 全 generator が決定論的に妥当なタイルを返すこと。

エージェントが optimized.py を変更した後も、このテストを
コントローラが試行前に実行する (§8 step 6)。
"""

from __future__ import annotations

import numpy as np
import pytest

from experiments.generator.base import GenContext
from experiments.runner import _load_generator

CTX = GenContext(palette=[(84, 88, 54), (62, 66, 46), (120, 116, 84), (140, 134, 102)],
                 tile_size=64, scenes=[], seed_base=123)


@pytest.mark.parametrize("name", ["solid", "camo", "random"])
def test_control_generators_deterministic(name):
    gen = _load_generator(name)
    a = gen.generate(0, 42, {}, CTX)
    b = gen.generate(0, 42, {}, CTX)
    assert a.tile.shape == (64, 64, 3) and a.tile.dtype == np.uint8
    assert np.array_equal(a.tile, b.tile)


def test_random_matches_camo_ink_area():
    from experiments.generator.base import ink_area_fraction
    camo = _load_generator("camo").generate(0, 42, {}, CTX).tile
    rand = _load_generator("random").generate(0, 42, {}, CTX).tile
    fc = ink_area_fraction(camo, CTX.palette[0])
    fr = ink_area_fraction(rand, CTX.palette[0])
    assert abs(fc - fr) < 0.1  # 同色・同面積の対照条件


def test_optimized_contract():
    pytest.importorskip("torch")
    pytest.importorskip("torchvision")
    gen = _load_generator("optimized")
    scenes = [_FakeScene() for _ in range(2)]
    ctx = GenContext(palette=CTX.palette, tile_size=64, scenes=scenes, seed_base=123)
    spec = gen.generate(0, 42, {"steps": 1, "batch_images": 2}, ctx)
    assert spec.tile.shape == (64, 64, 3) and spec.tile.dtype == np.uint8


class _FakeScene:
    image = np.full((128, 128, 3), 128, dtype=np.uint8)
    clothing_mask = np.zeros((128, 128), dtype=bool)
    clothing_mask[40:90, 40:90] = True
