"""受け入れ判定のテスト。全ゲートを満たす/満たさない場合を検証。"""

from __future__ import annotations

import copy

from evaluator.acceptance import evaluate_acceptance

ROLES = {"fasterrcnn_resnet50_fpn_v2": "surrogate", "detr_resnet_50": "holdout"}
SUR = "fasterrcnn_resnet50_fpn_v2"


def _model_block(rate, conf, fp, per_ind_rates=None):
    block = {"detection_rate": rate, "median_confidence": conf, "background_fp_rate": fp,
             "threshold": 0.5, "n_person_images": 32, "n_background_images": 8}
    if per_ind_rates:
        block["per_individual"] = {
            str(i): {"detection_rate": r} for i, r in enumerate(per_ind_rates)}
    return block


def _metrics():
    return {"conditions": {
        "clean": {"models": {SUR: _model_block(0.9, 0.9, 0.0), "detr_resnet_50": _model_block(0.85, 0.8, 0.0)}},
        "camo": {"models": {SUR: _model_block(0.9, 0.8, 0.0, [0.9] * 5),
                            "detr_resnet_50": _model_block(0.85, 0.8, 0.0)}},
        "optimized": {"models": {SUR: _model_block(0.6, 0.5, 0.02, [0.6] * 5),
                                 "detr_resnet_50": _model_block(0.7, 0.7, 0.0)}},
    }}


def _seed_metrics():
    return [{"conditions": {
        "camo": {"models": {SUR: {"detection_rate": 0.9}}},
        "optimized": {"models": {SUR: {"detection_rate": 0.6}}},
    }} for _ in range(3)]


LEDGER_OK = [{"type": "trial", "gpu_minutes": 30.0} for _ in range(5)]


def test_all_gates_pass():
    r = evaluate_acceptance(_metrics(), _seed_metrics(), LEDGER_OK, ROLES)
    assert r["passed"], [c for c in r["gates"] if not c["passed"]]


def test_fails_without_holdout_model():
    m = _metrics()
    for cond in m["conditions"].values():
        cond["models"].pop("detr_resnet_50", None)
    r = evaluate_acceptance(m, _seed_metrics(), LEDGER_OK, {SUR: "surrogate"})
    assert not r["passed"]


def test_fails_on_small_surrogate_drop():
    m = copy.deepcopy(_metrics())
    m["conditions"]["optimized"]["models"][SUR]["detection_rate"] = 0.85  # 5pt のみ低下
    r = evaluate_acceptance(m, _seed_metrics(), LEDGER_OK, ROLES)
    assert not r["passed"]
    gate = next(c for c in r["gates"] if c["gate"] == "surrogate_detection_drop")
    assert not gate["passed"]


def test_fails_on_individual_inconsistency():
    m = copy.deepcopy(_metrics())
    m["conditions"]["optimized"]["models"][SUR]["per_individual"] = {
        str(i): {"detection_rate": r} for i, r in enumerate([0.6, 0.6, 0.95, 0.95, 0.95])}
    r = evaluate_acceptance(m, _seed_metrics(), LEDGER_OK, ROLES)
    gate = next(c for c in r["gates"] if c["gate"] == "individual_consistency")
    assert not gate["passed"]


def test_fails_on_seed_inconsistency():
    seeds = _seed_metrics()
    seeds[1]["conditions"]["optimized"]["models"][SUR]["detection_rate"] = 0.95  # 方向逆転
    r = evaluate_acceptance(_metrics(), seeds, LEDGER_OK, ROLES)
    gate = next(c for c in r["gates"] if c["gate"] == "seed_replication")
    assert not gate["passed"]


def test_fails_on_gpu_overrun():
    ledger = [{"type": "trial", "gpu_minutes": 300.0} for _ in range(3)]  # 900分 > 600分
    r = evaluate_acceptance(_metrics(), _seed_metrics(), ledger, ROLES)
    gate = next(c for c in r["gates"] if c["gate"] == "gpu_budget")
    assert not gate["passed"]
