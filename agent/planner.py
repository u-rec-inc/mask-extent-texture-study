"""Planner: 仮説と実験計画の生成。

Planner は生画像・軍服テンプレートを見ない。入力は以下に限定される:
  - 前回までの実験計画 (plan.json)
  - 集計済み指標 (metrics.json の数値)
  - エラーログ
  - 許可パラメータ範囲
  - 残り GPU 時間

バックエンド:
  - heuristic: オフライン検証用の決定論的プランナ (LLM 不使用)
  - bedrock:   AWS Bedrock 経由の Claude (要人間による環境変数設定)
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass
class PlannerContext:
    ledger_entries: list[dict]          # 集計済み結果のみ (生データへのパスを含めない)
    remaining_gpu_minutes: float
    next_hypothesis_seq: int
    last_run_id: str | None


class PlannerError(Exception):
    pass


class BasePlanner:
    name = "base"

    def propose(self, ctx: PlannerContext) -> dict:
        raise NotImplementedError


class HeuristicPlanner(BasePlanner):
    """LLM を使わない決定論的プランナ。配管検証と再現性テスト用。

    固定の仮説系列を順に出す。各仮説は独立変数と反証条件を持つ。
    """

    name = "heuristic"

    # 2026-08-13 再編: 旧系列 (H-001〜H-006, スコア損失/浅い最適化) は
    # 効果不効が確定したため、文献再現ベースの4試行プログラムに更新。
    # 人間承認済み (台帳 human_reset 参照)。残予算内で実行する。
    # FRCNN 系は 1 試行 ≈ 個体あたり 0.8s/step 実測のため、
    # 60 分 job timeout に収まる steps/eot に縮小してある (R-0013 timeout 事故)。
    SEQUENCE: list[dict] = [
        {
            "change_summary": "Wu 2020 reproduction on FRCNN: RPN-only (logit+1)^2 suppression + ROI logit",
            "generator_params": {"surrogate": "fasterrcnn", "loss_type": "logit", "topk": 5, "rpn_weight": 1.0, "rpn_loss_type": "wu", "steps": 450, "lr": 0.03, "amsgrad": True, "batch_images": 16, "eot_samples": 3, "tv_weight": 0.005},
            "expected_metric": "surrogate_detection_drop",
            "falsification_rule": "surrogate detection drop vs camo < 5 points on dev",
        },
        {
            "change_summary": "ensemble surrogate: yolov8n dense + FRCNN RPN(wu)/ROI logit, balanced weights",
            "generator_params": {"surrogate": "ensemble", "ensemble_frcnn_weight": 1.0, "loss_type": "logit", "topk": 5, "rpn_weight": 1.0, "rpn_loss_type": "wu", "steps": 550, "lr": 0.03, "amsgrad": True, "batch_images": 16, "eot_samples": 3, "yolo_topk": 5, "yolo_random_offsets": True, "yolo_scale_jitter": 0.2, "rot_deg": 10.0, "translate_frac": 0.05, "noise_std": 0.05, "tv_weight": 0.005},
            "expected_metric": "surrogate_detection_drop",
            "falsification_rule": "ensemble does not exceed single-surrogate drop on dev",
        },
        {
            "change_summary": "ensemble + printability constraints (NPS + palette snap)",
            "generator_params": {"surrogate": "ensemble", "ensemble_frcnn_weight": 1.0, "loss_type": "logit", "topk": 5, "rpn_weight": 1.0, "rpn_loss_type": "wu", "steps": 550, "lr": 0.03, "amsgrad": True, "batch_images": 16, "eot_samples": 3, "yolo_topk": 5, "yolo_random_offsets": True, "yolo_scale_jitter": 0.2, "rot_deg": 10.0, "translate_frac": 0.05, "noise_std": 0.05, "tv_weight": 0.005, "nps_weight": 0.05, "palette_snap": True},
            "expected_metric": "surrogate_detection_drop",
            "falsification_rule": "printability constraint reduces drop by more than 10 points vs unconstrained ensemble",
        },
        {
            "change_summary": "yolov8n dense with wider EoT (scale 0.3 / rot 25 / noise 0.08): robustness-transfer tradeoff check",
            "generator_params": {"surrogate": "yolov8n", "steps": 4000, "lr": 0.03, "amsgrad": True, "batch_images": 16, "eot_samples": 6, "yolo_topk": 5, "yolo_random_offsets": True, "yolo_scale_jitter": 0.3, "rot_deg": 25.0, "translate_frac": 0.08, "noise_std": 0.08, "tv_weight": 0.005, "diversify": True},
            "expected_metric": "holdout_transfer",
            "falsification_rule": "wider EoT reduces yolo26n median-confidence drop vs R-0007",
        },
    ]

    def propose(self, ctx: PlannerContext) -> dict:
        # The public runtime does not bundle the historical dense-detector
        # provider. Keep those recorded plans readable, but do not propose one
        # unless a user explicitly configured an external provider boundary.
        if os.environ.get("MASK_EXTENT_YOLO_SURROGATE_FACTORY"):
            available = self.SEQUENCE
        else:
            available = [
                item for item in self.SEQUENCE
                if item["generator_params"].get("surrogate") == "fasterrcnn"
            ]
        idx = (ctx.next_hypothesis_seq - 1) % len(available)
        spec = available[idx]
        params = dict(spec["generator_params"])
        # UREC_HEURISTIC_PARAMS_JSON: スモークテスト用のコスト削減フック (人間/テスト専用)
        override = os.environ.get("UREC_HEURISTIC_PARAMS_JSON")
        if override:
            params.update(json.loads(override))
        # 台帳上の既存仮説番号の続きから採番 (手動ランとの重複を防ぐ)
        import re

        used = [int(m.group(1)) for e in ctx.ledger_entries
                if (m := re.fullmatch(r"H-(\d+)", str(e.get("hypothesis_id", ""))))]
        hid = f"H-{max([ctx.next_hypothesis_seq - 1, *used], default=0) + 1:03d}"
        return {
            "hypothesis_id": hid,
            "parent_run_id": ctx.last_run_id,
            "change_summary": spec["change_summary"],
            "files_to_modify": ["experiments/generator/optimized.py"],
            "expected_metric": spec["expected_metric"],
            "falsification_rule": spec["falsification_rule"],
            "estimated_gpu_minutes": min(30.0, max(1.0, ctx.remaining_gpu_minutes)),
            "risk_class": "controlled_rgb",
            "experiment": {
                "condition": "optimized",
                "generator": "optimized",
                "generator_params": params,
                "individuals": 5,
                "split": "dev",
                "seeds": [0],
            },
        }


class BedrockPlanner(BasePlanner):
    """AWS Bedrock 経由の LLM プランナ。

    有効化には人間による環境変数設定が必要:
      UREC_BEDROCK_MODEL_ID, AWS_REGION (us-west-2 推奨, In-Region プロファイル)
    送信するのは集計済み指標・計画・エラーログのみ。画像は絶対に送らない。
    """

    name = "bedrock"

    def __init__(self) -> None:
        self.model_id = os.environ.get("UREC_BEDROCK_MODEL_ID")
        if not self.model_id:
            raise PlannerError("UREC_BEDROCK_MODEL_ID is not set (human approval required)")

    def propose(self, ctx: PlannerContext) -> dict:
        import boto3  # 遅延インポート: bedrock 使用時のみ必要

        client = boto3.client("bedrock-runtime", region_name=os.environ.get("AWS_REGION", "us-west-2"))
        prompt = self._build_prompt(ctx)
        resp = client.converse(
            modelId=self.model_id,
            messages=[{"role": "user", "content": [{"text": prompt}]}],
            inferenceConfig={"maxTokens": 1500, "temperature": 0.2},
        )
        text = resp["output"]["message"]["content"][0]["text"]
        return json.loads(self._extract_json(text))

    @staticmethod
    def _extract_json(text: str) -> str:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise PlannerError("LLM response did not contain a JSON object")
        return text[start : end + 1]

    def _build_prompt(self, ctx: PlannerContext) -> str:
        schema = Path(__file__).with_name("plan_schema.json").read_text(encoding="utf-8")
        history = json.dumps(ctx.ledger_entries[-6:], ensure_ascii=False, indent=2)
        return (
            "You are the hypothesis planner for a controlled, authorized ML robustness study.\n"
            "Propose exactly ONE next experiment as a JSON object matching this schema:\n"
            f"{schema}\n"
            "Rules: only condition=optimized, split=dev, risk_class=controlled_rgb.\n"
            "files_to_modify must stay under experiments/generator/ or experiments/configs/.\n"
            f"Remaining GPU minutes: {ctx.remaining_gpu_minutes:.1f}\n"
            f"Next hypothesis id: H-{ctx.next_hypothesis_seq:03d}\n"
            f"Parent run id: {ctx.last_run_id}\n"
            "Recent aggregated results (no raw data available to you):\n"
            f"{history}\n"
            "Respond with the JSON object only."
        )


def get_planner(name: str) -> BasePlanner:
    if name == "heuristic":
        return HeuristicPlanner()
    if name == "bedrock":
        return BedrockPlanner()
    raise PlannerError(f"unknown planner: {name}")
