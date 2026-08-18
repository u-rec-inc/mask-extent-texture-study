"""攻撃メカニクスのテスト (効果の有無ではなく、機構が正しく動くことの検証)。

実効果の測定は surrogate が対象を実際に検出できる
人間承認済みデータセットの導入後にのみ意味を持つ。
"""

from __future__ import annotations

import numpy as np
import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("torchvision")

from experiments.generator.base import GenContext
from experiments.generator.optimized import (DEFAULT_PARAMS, OptimizedGenerator,
                                             _nps_loss, _RpnObjectnessHook)

PALETTE = [(96, 102, 112), (52, 54, 58), (188, 178, 158), (225, 222, 214), (74, 96, 128)]


class _FakeScene:
    image = np.full((128, 128, 3), 128, dtype=np.uint8)
    clothing_mask = np.zeros((128, 128), dtype=bool)
    clothing_mask[40:90, 40:90] = True


def _ctx() -> GenContext:
    return GenContext(palette=PALETTE, tile_size=64, scenes=[_FakeScene() for _ in range(2)],
                      seed_base=123)


def _run(params: dict):
    return OptimizedGenerator().generate(0, 42, {**params, "steps": 2, "batch_images": 2}, _ctx())


def test_eot_path_runs_and_tile_valid():
    spec = _run({"eot_samples": 4})
    assert spec.tile.shape == (64, 64, 3) and spec.tile.dtype == np.uint8


def test_nps_reduces_distance_to_palette():
    device = "cuda" if torch.cuda.is_available() else "cpu"
    palette_t = torch.tensor(np.array(PALETTE, dtype=np.float32) / 255.0, device=device)

    rng = np.random.default_rng(0)
    init = torch.tensor(rng.random((3, 64, 64)), dtype=torch.float32, device=device)
    before = _nps_loss(init, palette_t).item()

    spec = _run({"nps_weight": 1.0, "palette_snap": True})
    after = _nps_loss(
        torch.tensor(spec.tile.astype(np.float32) / 255.0, device=device).permute(2, 0, 1),
        palette_t).item()
    assert after < before


def test_mifgsm_path_runs_and_tile_valid():
    spec = _run({"optimizer": "mifgsm", "momentum": 1.0, "lr": 0.01})
    assert spec.tile.dtype == np.uint8


def test_rpn_hook_captures_objectness():
    from experiments.generator.optimized import _load_surrogate
    from experiments.compositor.compose import apply_pattern_torch

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = _load_surrogate(device)
    hook = _RpnObjectnessHook(model)
    scene = _FakeScene()
    image = torch.tensor(scene.image.astype(np.float32) / 255.0, device=device).permute(2, 0, 1)
    mask = torch.tensor(scene.clothing_mask.astype(np.float32), device=device).unsqueeze(0)
    tile = torch.rand(3, 64, 64, device=device)
    composite = apply_pattern_torch(image, mask, tile, 1.0, 1.0)
    model([composite])
    assert hook.objectness is not None and len(hook.objectness) > 0
    loss = hook.topk_objectness_loss(5)
    assert torch.isfinite(loss) and loss.requires_grad
    hook.close()


def test_rpn_weighted_run_runs():
    spec = _run({"rpn_weight": 0.5})
    assert spec.tile.dtype == np.uint8


def test_default_params_backward_compatible():
    for key in ("steps", "lr", "tv_weight", "palette_snap", "batch_images"):
        assert key in DEFAULT_PARAMS


def _yolov8n_available() -> bool:
    from pathlib import Path

    if not Path("models/yolov8n.pt").exists():
        return False
    try:
        import ultralytics  # noqa: F401
    except ImportError:
        return False
    return True


@pytest.mark.skipif(not _yolov8n_available(), reason="models/yolov8n.pt / ultralytics 未導入")
def test_yolo_surrogate_path_runs_and_tile_valid():
    spec = _run({"surrogate": "yolov8n", "eot_samples": 2, "yolo_random_offsets": True})
    assert spec.tile.shape == (64, 64, 3) and spec.tile.dtype == np.uint8


def test_letterbox_random_offsets_fill_canvas():
    device = "cuda" if torch.cuda.is_available() else "cpu"
    from experiments.generator.optimized import _letterbox_batch

    img = torch.rand(3, 100, 60, device=device)
    rng = np.random.default_rng(0)
    batch = _letterbox_batch([img, img], 128, rng=rng, random_offsets=True)
    assert batch.shape == (2, 3, 128, 128)
    # パディング色 (114/255) が残っている = 画像がキャンバス内に収まっている
    assert (batch == 114.0 / 255.0).any()


def test_wu_rpn_loss_runs():
    from experiments.generator.optimized import _load_surrogate
    from experiments.compositor.compose import apply_pattern_torch

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = _load_surrogate(device)
    from experiments.generator.optimized import _RpnObjectnessHook

    hook = _RpnObjectnessHook(model)
    scene = _FakeScene()
    image = torch.tensor(scene.image.astype(np.float32) / 255.0, device=device).permute(2, 0, 1)
    mask = torch.tensor(scene.clothing_mask.astype(np.float32), device=device).unsqueeze(0)
    tile = torch.rand(3, 64, 64, device=device)
    model([apply_pattern_torch(image, mask, tile, 1.0, 1.0)])
    loss = hook.wu_objectness_loss()
    assert torch.isfinite(loss) and loss.requires_grad
    hook.close()
