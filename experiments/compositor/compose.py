"""パターンの人物シーンへの合成。

全条件で同一の画像・変換乱数・人物位置を使うため、
合成パラメータは呼び出し側がシード固定で決める。
"""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageEnhance


def tile_to_size(tile: np.ndarray, height: int, width: int, scale: float = 1.0) -> np.ndarray:
    """タイルを scale 付きで敷き詰め、(height, width) に切り出す。"""
    if scale != 1.0:
        new_w = max(1, int(tile.shape[1] * scale))
        new_h = max(1, int(tile.shape[0] * scale))
        tile = np.asarray(Image.fromarray(tile).resize((new_w, new_h), Image.BILINEAR))
    th, tw = tile.shape[:2]
    rep_h = height // th + 2
    rep_w = width // tw + 2
    tiled = np.tile(tile, (rep_h, rep_w, 1))
    return tiled[:height, :width]


def apply_pattern(
    image: np.ndarray,
    clothing_mask: np.ndarray,
    tile: np.ndarray,
    brightness: float = 1.0,
    scale: float = 1.0,
) -> np.ndarray:
    """代理人物領域マスクへタイルを直接置換合成する（評価用・非微分）。"""
    h, w = image.shape[:2]
    tiled = tile_to_size(tile, h, w, scale).astype(np.float32)
    out = image.astype(np.float32)
    m = clothing_mask.astype(np.float32)[..., None]
    out = out * (1.0 - m) + tiled * m
    out = np.clip(out, 0, 255).astype(np.uint8)
    if brightness != 1.0:
        out = np.asarray(ImageEnhance.Brightness(Image.fromarray(out)).enhance(brightness))
    return out


def apply_pattern_torch(image, mask, tile_t, brightness: float = 1.0, scale: float = 1.0,
                        contrast: float = 1.0):
    """微分可能版。image: (3,H,W) float [0,1], mask: (1,H,W) float, tile_t: (3,h,w) float。"""
    import torch
    import torch.nn.functional as F

    _, h, w = image.shape
    t = tile_t.unsqueeze(0)
    if scale != 1.0:
        th = max(1, int(tile_t.shape[1] * scale))
        tw = max(1, int(tile_t.shape[2] * scale))
        t = F.interpolate(t, size=(th, tw), mode="bilinear", align_corners=False)
    th, tw = t.shape[2], t.shape[3]
    rep_h = h // th + 2
    rep_w = w // tw + 2
    tiled = t.repeat(1, 1, rep_h, rep_w)[:, :, :h, :w][0]
    if brightness != 1.0:
        tiled = torch.clamp(tiled * brightness, 0.0, 1.0)
    if contrast != 1.0:
        tiled = torch.clamp((tiled - 0.5) * contrast + 0.5, 0.0, 1.0)
    return image * (1.0 - mask) + tiled * mask
