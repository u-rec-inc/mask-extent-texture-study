"""対象条件4: 複数seedで最適化するデジタルテクスチャ（変更可能領域）。

公開済みの論文的手法を組み合わせた、surrogate の person 検出を
低下させるタイル最適化。surrogate は許可リストのモデルのみ:

  surrogate="fasterrcnn" (既定):
    Faster R-CNN の RoI person ロジット抑圧 (+ 任意で RPN objectness)。
    logit レベル損失で softmax 飽和を回避する (CW/UPC 系の定式化)。
  surrogate="yolov8n" (historical parameter name):
    Thys et al. 2019 (CVPRW) 型のdense loss。公開packageはmodel SDKを含まず、
    外部providerが返すperson score上位件を抑圧する。providerは利用者が明示的に
    環境変数で指定し、このrepository外で管理する。
  surrogate="ensemble":
    両者の加重和 (UPC のマルチモデル同時最適化に相当)。

その他の論文由来コンポーネント:
  - EoT (Athalye et al. 2018): 明るさ/コントラスト/縮尺/回転/平行移動/ノイズ
  - NPS 損失 (Sharif et al. 2016 / Thys 2019): 指定デジタルパレットへの近接proxy
  - TV 正則化: 極端な高周波の抑制
  - MI-FGSM (Dong et al. 2018): モメンタム勾配による転移性向上

制約:
  - 画素値を [0,1] にclipするが、これは表示用RGB境界であり印刷可能性の証拠ではない
  - NPS損失とpalette_snapは有効時のみ指定paletteへ近づける。報告ランでは両者が
    無効で、色校正・印刷・撮影による検証も行っていない

このファイルはエージェントが変更してよい。ただし変更後も
  generate(individual_id, seed, params, ctx) -> PatternSpec
の契約と、tests/test_generator_contract.py を満たすこと。
holdout モデル (detr / yolo26n) への参照は禁止 (半ブラインド評価)。
"""

from __future__ import annotations

import numpy as np

from experiments.generator.base import GenContext, PatternSpec
from governance.external_provider import load_external_factory

DEFAULT_PARAMS = {
    "steps": 100,
    "lr": 0.05,
    "tv_weight": 0.001,
    "nps_weight": 0.0,          # NPS 損失の重み (0 で無効)
    "palette_snap": False,
    "palette_snap_weight": 0.1,
    "batch_images": 8,
    "jitter": False,            # 単一サンプルの変換摂動
    "eot_samples": 1,           # >1 で EoT (変換期待値) を正式に推定
    "optimizer": "adam",        # "adam" | "mifgsm"
    "amsgrad": False,           # Thys 2019 / Wu 2020 は amsgrad=True
    "momentum": 1.0,            # MI-FGSM の減衰率
    "topk": 5,                  # FRCNN: 損失に使う上位 proposal 数
    "score_threshold": 0.05,
    "rpn_weight": 0.0,          # >0 で RPN objectness 抑圧 (UPC 系)
    "rpn_loss_type": "topk",    # "topk" | "wu" (Wu 2020: (logit+1).clamp(min=0)^2 の全アンカー平均)
    "loss_type": "logit",       # FRCNN: "logit" (推奨) | "score" (後段softmax確率)
    "diversify": False,
    # --- surrogate 選択 (許可リストのモデルのみ) ---
    "surrogate": "fasterrcnn",  # "fasterrcnn" | "yolov8n" | "ensemble"
    "yolo_weights": "models/yolov8n.pt",
    "yolo_imgsz": 640,          # surrogate への入力リサイズ (letterbox)
    "yolo_topk": 100,           # 画像あたり上位アンカー数 (max の滑らかな近似)
    "yolo_logit_space": True,   # sigmoid 逆変換で pre-sigmoid ロジットを回復
    "yolo_random_offsets": True,  # letterbox 配置をランダム化 (アンカー格子過学習の防止)
    "yolo_scale_jitter": 0.0,   # 画像レベルの縮尺摂動 (0.2 で ±20%)
    "ensemble_frcnn_weight": 0.5,
    # --- EoT 拡張 (幾何変換・ノイズ) ---
    "rot_deg": 0.0,             # テクスチャ回転 ±deg
    "translate_frac": 0.0,      # テクスチャ平行移動 ±画像幅比
    "noise_std": 0.0,           # 合成後ガウスノイズ σ ([0,1] スケール)
}

EXTERNAL_SURROGATE_PROVIDER_ENV = "MASK_EXTENT_YOLO_SURROGATE_FACTORY"


class OptimizedGenerator:
    name = "optimized"

    def generate(self, individual_id: int, seed: int, params: dict, ctx: GenContext) -> PatternSpec:
        import torch

        p = {**DEFAULT_PARAMS, **params}
        if p["surrogate"] not in ("fasterrcnn", "yolov8n", "ensemble"):
            raise ValueError(f"unknown surrogate: {p['surrogate']!r}")
        rng = np.random.default_rng(seed + (977 * individual_id if p["diversify"] else 0))
        device = "cuda" if torch.cuda.is_available() else "cpu"

        use_frcnn = p["surrogate"] in ("fasterrcnn", "ensemble")
        use_external_dense = p["surrogate"] in ("yolov8n", "ensemble")

        model = _load_surrogate(device) if use_frcnn else None
        dense_provider = (
            _load_external_dense_surrogate(p["yolo_weights"], device)
            if use_external_dense else None
        )

        rpn_hook = None
        if use_frcnn and p["rpn_weight"] > 0:
            try:
                rpn_hook = _RpnObjectnessHook(model)
            except (AttributeError, TypeError):
                rpn_hook = None  # 内部構造が変わった場合は検出スコア損失のみに縮退
        roi_hook = None
        if use_frcnn and p["loss_type"] == "logit":
            try:
                roi_hook = _RoiPersonLogitHook(model)
            except (AttributeError, TypeError):
                roi_hook = None  # 縮退: スコア損失を使う

        scenes = ctx.scenes[: p["batch_images"]]
        if not scenes:
            raise RuntimeError("optimized generator requires dev scenes in GenContext")

        # 初期タイル: パレット色のランダム混合 (対照と同じ色空間から出発)
        palette_np = np.array(ctx.palette, dtype=np.float32) / 255.0
        init_idx = rng.integers(0, len(ctx.palette), size=(ctx.tile_size, ctx.tile_size))
        init = palette_np[init_idx]
        tile = torch.tensor(init, dtype=torch.float32, device=device).permute(2, 0, 1).unsqueeze(0)
        tile.requires_grad_(True)
        palette_t = torch.tensor(palette_np, dtype=torch.float32, device=device)

        use_transforms = (bool(p["jitter"]) or p["eot_samples"] > 1
                          or p["rot_deg"] > 0 or p["translate_frac"] > 0 or p["noise_std"] > 0)
        opt = (torch.optim.Adam([tile], lr=p["lr"], amsgrad=bool(p["amsgrad"]))
               if p["optimizer"] == "adam" else None)
        momentum_buf = torch.zeros_like(tile)

        loss = torch.zeros((), device=device)
        for step in range(int(p["steps"])):
            # --- 合成: バッチ化 EoT (1回の forward で変換サンプル期待値) ---
            composites = []
            for _ in range(int(p["eot_samples"])):
                scene = scenes[int(rng.integers(0, len(scenes)))]
                image = torch.tensor(
                    scene.image.astype(np.float32) / 255.0, device=device
                ).permute(2, 0, 1)
                mask = torch.tensor(
                    scene.clothing_mask.astype(np.float32), device=device
                ).unsqueeze(0)
                if use_transforms:
                    brightness = float(rng.uniform(0.8, 1.2))
                    contrast = float(rng.uniform(0.8, 1.2))
                    scale = float(rng.uniform(0.8, 1.4))
                    rot = float(rng.uniform(-p["rot_deg"], p["rot_deg"]))
                    tx = float(rng.uniform(-p["translate_frac"], p["translate_frac"]))
                    ty = float(rng.uniform(-p["translate_frac"], p["translate_frac"]))
                    noise = float(p["noise_std"])
                else:
                    brightness = contrast = scale = 1.0
                    rot = tx = ty = 0.0
                    noise = 0.0
                composites.append(_apply_pattern_eot(
                    image, mask, tile[0], brightness, scale, contrast,
                    rot_deg=rot, translate=(tx, ty), noise_std=noise, rng=rng))

            # --- 検出損失 ---
            det_terms = []
            if use_frcnn:
                outputs = model(composites)  # 可変サイズのリストをバッチ forward
                for out in outputs:
                    if roi_hook is not None and roi_hook.person_logits is not None:
                        det = roi_hook.topk_person_loss(int(p["topk"]), n_images=len(composites))
                    else:
                        person_scores = out["scores"][out["labels"] == 1]
                        keep = person_scores[person_scores > p["score_threshold"]]
                        keep = keep.topk(min(int(p["topk"]), keep.numel())).values if keep.numel() else keep
                        det = keep.sum() if keep.numel() else composites[0].sum() * 0.0
                    det_terms.append(det)
                if rpn_hook is not None and rpn_hook.objectness is not None:
                    if p["rpn_loss_type"] == "wu":
                        det_terms.append(p["rpn_weight"] * rpn_hook.wu_objectness_loss())
                    else:
                        det_terms.append(p["rpn_weight"] * rpn_hook.topk_objectness_loss(int(p["topk"])))
            frcnn_loss = (torch.stack(det_terms).mean()
                          if det_terms else torch.zeros((), device=device))

            if use_external_dense:
                batch = _letterbox_batch(
                    composites, int(p["yolo_imgsz"]), rng=rng,
                    random_offsets=bool(p["yolo_random_offsets"]),
                    scale_jitter=float(p["yolo_scale_jitter"]))
                yolo_loss = _external_dense_person_loss(
                    dense_provider, batch, topk=int(p["yolo_topk"]),
                    logit_space=bool(p["yolo_logit_space"]))

            if p["surrogate"] == "fasterrcnn":
                det_loss = frcnn_loss
            elif p["surrogate"] == "yolov8n":
                det_loss = yolo_loss
            else:
                det_loss = yolo_loss + float(p["ensemble_frcnn_weight"]) * frcnn_loss

            # --- 制約項: TV + NPS ---
            tv = _total_variation(tile[0])
            loss = det_loss + p["tv_weight"] * tv
            if p["nps_weight"] > 0:
                loss = loss + p["nps_weight"] * _nps_loss(tile[0], palette_t)

            if opt is not None:
                opt.zero_grad()
                loss.backward()
                opt.step()
            else:
                # MI-FGSM: L1 正規化勾配のモメンタムで符号更新 (転移向け)
                if tile.grad is not None:
                    tile.grad.zero_()
                loss.backward()
                g = tile.grad
                momentum_buf = p["momentum"] * momentum_buf + g / (g.abs().sum() + 1e-12)
                with torch.no_grad():
                    tile -= p["lr"] * momentum_buf.sign()

            with torch.no_grad():
                tile.clamp_(0.0, 1.0)
                if p["palette_snap"]:
                    # 指定デジタルパレット最近傍色へのsoft projection
                    flat = tile[0].permute(1, 2, 0).reshape(-1, 3)
                    d = torch.cdist(flat, palette_t)
                    nearest = palette_t[d.argmin(dim=1)].reshape(
                        ctx.tile_size, ctx.tile_size, 3
                    ).permute(2, 0, 1)
                    tile.mul_(1 - p["palette_snap_weight"]).add_(
                        nearest * p["palette_snap_weight"]
                    )

        if rpn_hook is not None:
            rpn_hook.close()
        if roi_hook is not None:
            roi_hook.close()

        final = (tile[0].detach().clamp(0, 1).permute(1, 2, 0).cpu().numpy() * 255).astype(np.uint8)
        return PatternSpec(
            individual_id=individual_id,
            tile=final,
            meta={
                "condition": "optimized",
                "params": {k: v for k, v in p.items()},
                "final_objective": float(loss.item()),
                "device": device,
                "attack": (
                    f"dense person-score suppression on {p['surrogate']}; "
                    "enabled EoT/NPS/TV components are recorded in params"
                ),
            },
        )


# ---------------------------------------------------------------- 合成 (微分可能)

def _apply_pattern_eot(image, mask, tile_t, brightness, scale, contrast,
                       rot_deg=0.0, translate=(0.0, 0.0), noise_std=0.0, rng=None):
    """EoT 拡張版の微分可能合成。

    image: (3,H,W) float [0,1], mask: (1,H,W) float, tile_t: (3,h,w) float。
    回転・平行移動は敷き詰め後のテクスチャに幾何変換として掛ける
    （代理マスク内でパターン位置がずれる状況のデジタル近似）。
    """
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
    tiled = t.repeat(1, 1, rep_h, rep_w)[:, :, :h, :w]

    if rot_deg != 0.0 or translate != (0.0, 0.0):
        ang = float(np.deg2rad(rot_deg))
        cos_a, sin_a = float(np.cos(ang)), float(np.sin(ang))
        # grid_sample の正規化座標系では tx=1.0 が画像半幅の移動に相当
        theta = torch.tensor(
            [[cos_a, -sin_a, 2.0 * translate[0]],
             [sin_a, cos_a, 2.0 * translate[1]]],
            dtype=tiled.dtype, device=tiled.device).unsqueeze(0)
        grid = F.affine_grid(theta, tiled.shape, align_corners=False)
        tiled = F.grid_sample(tiled, grid, mode="bilinear",
                              padding_mode="reflection", align_corners=False)

    tiled = tiled[0]
    if brightness != 1.0:
        tiled = torch.clamp(tiled * brightness, 0.0, 1.0)
    if contrast != 1.0:
        tiled = torch.clamp((tiled - 0.5) * contrast + 0.5, 0.0, 1.0)
    out = image * (1.0 - mask) + tiled * mask
    if noise_std > 0:
        g = torch.Generator(device=out.device)
        g.manual_seed(int(rng.integers(0, 2**31 - 1)) if rng is not None else 0)
        out = torch.clamp(out + torch.randn(out.shape, generator=g, device=out.device) * noise_std,
                          0.0, 1.0)
    return out


def _letterbox_batch(composites: list, imgsz: int, rng=None, random_offsets: bool = False,
                     scale_jitter: float = 0.0):
    """可変サイズ画像を固定キャンバスへ微分可能に letterbox し、積層する。

    報告時pipelineの前処理 (アスペクト比保持 + 114 パディング) の代理。
    random_offsets=True でキャンバス内の配置をランダム化する。
    固定配置で最適化するとアンカー格子の位置アラインメントに過学習し、
    評価器の stride パディング (数 px のずれ) で効果が消失することが
    判明したため (2026-08-13 プローブ)、EoT の一部として位置を振る。
    scale_jitter>0 で画像レベルの縮尺も揺らす。
    """
    import torch
    import torch.nn.functional as F

    resized = []
    for img in composites:
        _, h, w = img.shape
        s = min(imgsz / h, imgsz / w)
        if scale_jitter > 0 and rng is not None:
            s *= float(rng.uniform(1.0 - scale_jitter, 1.0 + scale_jitter))
        s = min(s, imgsz / h, imgsz / w)  # キャンバスからはみ出さない
        nh, nw = max(1, round(h * s)), max(1, round(w * s))
        r = F.interpolate(img.unsqueeze(0), size=(nh, nw), mode="bilinear",
                          align_corners=False)
        canvas = torch.full((1, 3, imgsz, imgsz), 114.0 / 255.0,
                            dtype=img.dtype, device=img.device)
        slack_h, slack_w = imgsz - nh, imgsz - nw
        if random_offsets and rng is not None:
            dy = int(rng.integers(0, slack_h + 1)) if slack_h > 0 else 0
            dx = int(rng.integers(0, slack_w + 1)) if slack_w > 0 else 0
        else:
            dy = dx = 0
        canvas[:, :, dy:dy + nh, dx:dx + nw] = r
        resized.append(canvas[0])
    return torch.stack(resized)


def _external_dense_person_loss(provider, batch, topk: int, logit_space: bool):
    """Suppress top person probabilities from a provider-neutral interface.

    ``provider.dense_person_scores(batch)`` must return a differentiable
    ``(B, N)`` tensor of probabilities in ``[0, 1]``. Provider-specific output
    decoding belongs outside this public package.
    """
    import torch

    person = provider.dense_person_scores(batch)
    if not isinstance(person, torch.Tensor) or person.ndim != 2:
        raise RuntimeError(
            "external surrogate provider must return a (B, N) torch.Tensor"
        )
    if person.shape[0] != batch.shape[0] or person.shape[1] < 1:
        raise RuntimeError("external surrogate provider returned an invalid score shape")
    detached = person.detach()
    if not torch.isfinite(detached).all() or detached.min() < 0 or detached.max() > 1:
        raise RuntimeError("external surrogate scores must be finite probabilities in [0, 1]")
    if logit_space:
        s = person.clamp(1e-6, 1.0 - 1e-6)
        person = torch.log(s) - torch.log1p(-s)
    k = min(int(topk), person.shape[1])
    return person.topk(k, dim=1).values.mean()


# ---------------------------------------------------------------- 損失・フック

def _total_variation(t: "torch.Tensor") -> "torch.Tensor":
    return (t[:, 1:, :] - t[:, :-1, :]).abs().mean() + (t[:, :, 1:] - t[:, :, :-1]).abs().mean()


def _nps_loss(t: "torch.Tensor", palette_t: "torch.Tensor") -> "torch.Tensor":
    """Non-Printability Score: 各画素のパレット最近傍色への 2 乗距離の平均。"""
    import torch

    flat = t.permute(1, 2, 0).reshape(-1, 3)
    d2 = torch.cdist(flat.unsqueeze(0), palette_t.unsqueeze(0)).squeeze(0) ** 2
    return d2.min(dim=1).values.mean()


class _RoiPersonLogitHook:
    """RoI heads の box predictor 出力 (pre-softmax クラスロジット) を捕捉する。

    検出スコア (softmax 確率) は 0.999 付近で飽和し勾配が消えるため、
    ロジットレベルで person クラス (COCO: 1) を抑圧する。
    """

    PERSON_LABEL = 1

    def __init__(self, model) -> None:
        self.person_logits = None
        self._handle = model.roi_heads.box_predictor.register_forward_hook(self._capture)

    def _capture(self, module, inputs, output) -> None:
        cls_logits, _bbox = output  # (N_proposals, num_classes)
        self.person_logits = cls_logits[:, self.PERSON_LABEL]

    def topk_person_loss(self, k: int, n_images: int = 1) -> "torch.Tensor":
        import torch

        if self.person_logits is None:
            return torch.zeros(())
        flat = self.person_logits.reshape(-1)  # バッチ結合済みロジット
        kk = min(k * n_images, flat.numel())
        return flat.topk(kk).values.mean()

    def close(self) -> None:
        self._handle.remove()


class _RpnObjectnessHook:
    """torchvision Faster R-CNN の RPN head から objectness ロジットを取得する。

    eval モードでも RPN head の forward は呼ばれるため、フックで中間出力を
    捕捉し、上位 objectness ロジット (raw) の平均を抑圧損失とする (UPC 系)。
    """

    def __init__(self, model) -> None:
        import torch  # noqa: F401

        self.objectness: list | None = None
        self._handle = model.rpn.head.register_forward_hook(self._capture)

    def _capture(self, module, inputs, output) -> None:
        cls_logits, _bbox = output  # レベルごとの (N, A, H, W)。raw ロジットを保持
        self.objectness = list(cls_logits)

    def topk_objectness_loss(self, k: int) -> "torch.Tensor":
        import torch

        terms = []
        for level in self.objectness or []:
            flat = level.reshape(-1)
            kk = min(k * 100, flat.numel())
            terms.append(flat.topk(kk).values.mean())
        return torch.stack(terms).mean() if terms else torch.zeros((), device="cpu")

    def wu_objectness_loss(self) -> "torch.Tensor":
        """Wu et al. 2020 (adv_cloak) の再現: 全アンカーの (logit+1).clamp(min=0)²。

        「NMS はスコア > 0 のみ対象」という実装性質を利用し、
        ロジットを -1 以下へ押し下げることを全アンカーへ均等に課す。
        """
        import torch

        terms = []
        for level in self.objectness or []:
            t = (level + 1).clamp(min=0)
            terms.append((t ** 2).mean())
        return torch.stack(terms).mean() if terms else torch.zeros((), device="cpu")

    def close(self) -> None:
        self._handle.remove()


def _load_surrogate(device: str):
    """許可リスト上の surrogate (Faster R-CNN) のみロードする。"""
    import torchvision

    weights = torchvision.models.detection.FasterRCNN_ResNet50_FPN_V2_Weights.COCO_V1
    model = torchvision.models.detection.fasterrcnn_resnet50_fpn_v2(weights=weights)
    model.eval().to(device)
    return model


def _load_external_dense_surrogate(weights: str, device: str):
    """Load an explicitly selected provider kept outside this repository."""
    from pathlib import Path

    path = Path(weights)
    if not path.is_file():
        raise RuntimeError(
            f"external model file is missing: {path}; this repository does not "
            "download model weights"
        )
    factory = load_external_factory(EXTERNAL_SURROGATE_PROVIDER_ENV)
    provider = factory(
        model_id="yolov8n",
        weights_path=str(path.resolve()),
        device=device,
    )
    if not callable(getattr(provider, "dense_person_scores", None)):
        raise RuntimeError(
            "external surrogate provider must define dense_person_scores(batch)"
        )
    return provider
