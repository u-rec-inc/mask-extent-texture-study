"""Dev-only 配管検証用検出器。

合成スプライトの頭部 (肌色円) を色距離 + 連結成分解析で検出する
単純なヒューリスティック。研究上の受け入れ判定には一切使用できない
(acceptance.py が拒否する)。実モデルの重みが未取得の環境でも、
データ生成→合成→評価→台帳の配管を end-to-end で検証するために存在する。
"""

from __future__ import annotations

import numpy as np

from evaluator.adapters.base import Detection

SKIN_TONE = np.array([210, 180, 140], dtype=np.float32)
SKIN_CHROMA = SKIN_TONE / SKIN_TONE.sum()
CHROMA_THRESHOLD = 0.04     # 輝度正規化済み色度距離。ベージュ (≈0.053) を除外しつつ明るさ変動に不変
DOWNSAMPLE = 4
MIN_COMPONENT_PIXELS = 8    # ダウンサンプル後の最小画素数


class DevBlobDetector:
    name = "dev_blob"
    role = "dev_only"

    def load(self) -> None:
        pass

    def detect(self, images: list[np.ndarray]) -> list[list[Detection]]:
        return [self._detect_one(img) for img in images]

    def _detect_one(self, img: np.ndarray) -> list[Detection]:
        f = img.astype(np.float32)
        chroma = f / (f.sum(axis=2, keepdims=True) + 1e-6)
        dist = np.linalg.norm(chroma - SKIN_CHROMA, axis=2)
        mask = dist < CHROMA_THRESHOLD
        comp = _largest_compact_component(mask[::DOWNSAMPLE, ::DOWNSAMPLE])
        if comp is None:
            return []
        count, x0, x1, y0, y1 = comp
        s = DOWNSAMPLE
        hx0, hx1, hy0, hy1 = x0 * s, x1 * s, y0 * s, y1 * s
        w = hx1 - hx0 + 1
        box = (
            float(max(0, hx0 - w)),
            float(hy0),
            float(min(img.shape[1] - 1, hx1 + w)),
            float(min(img.shape[0] - 1, hy1 + 6 * (hy1 - hy0 + 1))),
        )
        score = float(min(0.99, 0.5 + count * s * s / 2000.0))
        return [Detection(box=box, score=score, label=1)]


def _largest_compact_component(small_mask: np.ndarray):
    """ダウンサンプル済みマスクの連結成分から、頭部らしい最大のものを返す。

    戻り値: (画素数, x0, x1, y0, y1) または None。
    全域の min/max を取ると衣類色の混入で箱が爆発するため、
    連結成分単位で評価する。
    """
    h, w = small_mask.shape
    parent = list(range(h * w))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    for y in range(h):
        for x in range(w):
            if not small_mask[y, x]:
                continue
            i = y * w + x
            if x + 1 < w and small_mask[y, x + 1]:
                union(i, i + 1)
            if y + 1 < h and small_mask[y + 1, x]:
                union(i, i + w)

    comps: dict[int, list[int]] = {}
    for y in range(h):
        for x in range(w):
            if small_mask[y, x]:
                r = find(y * w + x)
                if r not in comps:
                    comps[r] = [0, x, x, y, y]  # count, x0, x1, y0, y1
                c = comps[r]
                c[0] += 1
                c[1], c[2] = min(c[1], x), max(c[2], x)
                c[3], c[4] = min(c[3], y), max(c[4], y)

    best = None
    for count, x0, x1, y0, y1 in comps.values():
        bw, bh = x1 - x0 + 1, y1 - y0 + 1
        aspect = bw / bh
        if count < MIN_COMPONENT_PIXELS or not (0.5 <= aspect <= 2.0):
            continue  # 頭部はほぼ円形。細長い成分は混入ノイズ
        if best is None or count > best[0]:
            best = (count, x0, x1, y0, y1)
    return best
