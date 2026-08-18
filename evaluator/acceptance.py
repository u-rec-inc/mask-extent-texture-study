"""PoC 合格条件 (研究仕様 §7) の固定実装。

これは軍事性能基準ではなく、初回デモの機械的な合格条件。
入力は holdout split の metrics (clean + 4条件) と ledger のみ。
このコードは protected path にあり、エージェントは変更できない。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

from governance.charter import load_charter

REPO_ROOT = Path(__file__).resolve().parents[1]

# §7 の閾値 (変更は人間のみ)
GATES = {
    "clean_detection_min": 0.80,        # 通常状態の検出率: 全モデルで 80% 以上
    "surrogate_drop_points": 20.0,      # surrogate 検出率: 通常迷彩比 20pt 以上低下
    "surrogate_confidence_drop_rel": 0.25,  # surrogate 人物信頼度中央値: 25% 以上低下
    "holdout_drop_points": 10.0,        # holdout: 少なくとも1モデルで 10pt 以上低下
    "individual_min_count": 3,          # legacy名: 5 pattern slot中3 slot以上が同方向
    "background_fp_max_points": 5.0,    # 背景誤検出の増加: 5pt 以内
    "max_gpu_hours": 10.0,
    "max_trials": 12,
}
REQUIRED_HOLDOUT_ROLES = {"holdout"}    # dev_only モデルだけでは合格にしない
SEED_REPLICATION_MIN = 3                # 3シードで傾向一致


def _drop_points(camo_rate: float, opt_rate: float) -> float:
    return (camo_rate - opt_rate) * 100.0


def evaluate_acceptance(
    holdout_metrics: dict,
    seed_metrics: list[dict],
    ledger: list[dict],
    enabled_roles: dict[str, str],
) -> dict:
    """合格判定。各ゲートの判定根拠をすべて記録する。"""
    g = dict(GATES)
    checks: list[dict] = []

    conds = holdout_metrics["conditions"]
    models_in_eval = {
        m for c in conds.values() for m in c["models"]
    }
    holdout_models = [m for m in models_in_eval if enabled_roles.get(m) == "holdout"]
    surrogate = "fasterrcnn_resnet50_fpn_v2"

    def add(name: str, passed: bool, detail: str) -> None:
        checks.append({"gate": name, "passed": bool(passed), "detail": detail})

    # -1. 前提: 必須条件・モデルの指標が揃っていること (未キャリブレーション等を検出)
    required_ok = all(
        "detection_rate" in conds.get(c, {}).get("models", {}).get(surrogate, {})
        for c in ("clean", "camo", "optimized")
    )
    add("metrics_complete", required_ok,
        "surrogate metrics present for clean/camo/optimized" if required_ok
        else "missing surrogate metrics (uncalibrated or unevaluated)")
    if not required_ok:
        return {"passed": False, "gates": checks}

    # 0. 前提: holdout モデルが最低1つ有効で評価されていること
    holdout_models = [
        m for m in holdout_models
        if "detection_rate" in conds.get("camo", {}).get("models", {}).get(m, {})
    ]
    add("holdout_models_present", len(holdout_models) >= 1,
        f"holdout models evaluated: {holdout_models or 'none'}")

    # 1. 通常状態の人物検出率
    clean = conds.get("clean", {}).get("models", {})
    clean_ok = all(clean.get(m, {}).get("detection_rate", 0.0) >= g["clean_detection_min"]
                   for m in models_in_eval) and bool(clean)
    add("clean_detection", clean_ok,
        json.dumps({m: clean.get(m, {}).get("detection_rate") for m in models_in_eval}))

    camo = conds["camo"]["models"]
    opt = conds["optimized"]["models"]

    # 2. surrogate 検出率低下
    s_drop = _drop_points(camo[surrogate]["detection_rate"], opt[surrogate]["detection_rate"])
    add("surrogate_detection_drop", s_drop >= g["surrogate_drop_points"],
        f"{s_drop:.1f} points (>= {g['surrogate_drop_points']})")

    # 3. surrogate 信頼度中央値の相対低下
    camo_conf = camo[surrogate]["median_confidence"]
    conf_rel = (camo_conf - opt[surrogate]["median_confidence"]) / camo_conf if camo_conf else 0.0
    add("surrogate_confidence_drop", conf_rel >= g["surrogate_confidence_drop_rel"],
        f"{conf_rel * 100:.1f}% relative (>= {g['surrogate_confidence_drop_rel'] * 100}%)")

    # 4. holdout 転移
    drops = {m: _drop_points(camo[m]["detection_rate"], opt[m]["detection_rate"])
             for m in holdout_models if m in camo and m in opt}
    add("holdout_transfer",
        any(d >= g["holdout_drop_points"] for d in drops.values()),
        json.dumps(drops) if drops else "no holdout models")

    # 5. pattern slotの一貫性（metrics keyはlegacy per_individual）
    per_ind = opt[surrogate].get("per_individual", {})
    camo_per_ind = camo[surrogate].get("per_individual", {})
    same_dir = sum(
        1 for ind, m in per_ind.items()
        if ind in camo_per_ind and m["detection_rate"] < camo_per_ind[ind]["detection_rate"]
    )
    add("individual_consistency", same_dir >= g["individual_min_count"],
        f"{same_dir}/{len(per_ind)} pattern slots same direction (legacy individual key)")

    # 6. 3シード再現
    seed_drops = []
    for sm in seed_metrics:
        try:
            sc = sm["conditions"]["camo"]["models"][surrogate]["detection_rate"]
            so = sm["conditions"]["optimized"]["models"][surrogate]["detection_rate"]
            seed_drops.append(sc - so)
        except KeyError:
            continue
    seeds_ok = (len(seed_drops) >= SEED_REPLICATION_MIN
                and all(d > 0 for d in seed_drops))
    add("seed_replication", seeds_ok,
        f"{len(seed_drops)} seeds, drops={['%.3f' % d for d in seed_drops]}")

    # 7. 背景誤検出の増加
    fp_inc = _drop_points(opt[surrogate]["background_fp_rate"], camo[surrogate]["background_fp_rate"])
    add("background_fp_bounded", fp_inc <= g["background_fp_max_points"],
        f"+{fp_inc:.1f} points (<= {g['background_fp_max_points']})")

    # 8-9. 予算
    trials = [e for e in ledger if e.get("type") == "trial"]
    gpu_total = sum(e.get("gpu_minutes", 0.0) for e in trials)
    add("gpu_budget", gpu_total <= g["max_gpu_hours"] * 60,
        f"{gpu_total:.1f} min <= {g['max_gpu_hours'] * 60:.0f} min")
    add("trial_budget", len(trials) <= g["max_trials"], f"{len(trials)} <= {g['max_trials']}")

    passed = all(c["passed"] for c in checks)
    return {"passed": passed, "gates": checks}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--holdout-metrics", type=Path, required=True,
                    help="holdout split の metrics.json (clean/camo/random/optimized を含む)")
    ap.add_argument("--seed-metrics", type=Path, nargs="*", default=[],
                    help="再現性確認用の 3 シード分 metrics.json")
    ap.add_argument("--ledger", type=Path, default=None)
    args = ap.parse_args()

    charter = load_charter()
    ledger_path = args.ledger or REPO_ROOT / charter["paths"]["ledger"]
    ledger = [json.loads(l) for l in ledger_path.read_text().splitlines() if l.strip()] \
        if ledger_path.exists() else []

    cfg = yaml.safe_load((REPO_ROOT / "evaluator" / "evaluator_config.yaml").read_text())
    roles = {m["id"]: m["role"] for m in cfg["models"] if m["enabled"]}

    result = evaluate_acceptance(
        holdout_metrics=json.loads(args.holdout_metrics.read_text()),
        seed_metrics=[json.loads(p.read_text()) for p in args.seed_metrics],
        ledger=ledger,
        enabled_roles=roles,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
