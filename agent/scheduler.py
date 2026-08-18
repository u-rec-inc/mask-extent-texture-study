"""停止判定 (固定ルール)。

LLM は続行/停止を決めない。以下の固定ルールのみで決定する。
  - 試行数が max_trials に到達
  - GPU 使用時間が予算上限に到達
  - 直近 no_improvement_stop 試行で設定済み最小幅を超える改善なし
"""

from __future__ import annotations

from dataclasses import dataclass

IMPROVEMENT_EPSILON = 1.0  # 検出率低下幅 (ポイント) がこれを超えたら改善とみなす


@dataclass
class SchedulerState:
    trials_used: int = 0
    gpu_minutes_used: float = 0.0
    best_objective: float = 0.0      # surrogate 検出率の camo 対比低下幅 (ポイント)
    no_improve_count: int = 0
    stopped: bool = False
    stop_reason: str | None = None


def objective_from_metrics(metrics: dict, baseline_detection_rate: float) -> float:
    """主要目的変数: dev split における surrogate 検出率の通常迷彩比低下幅 (ポイント)。"""
    try:
        opt = metrics["conditions"]["optimized"]["models"]["fasterrcnn_resnet50_fpn_v2"]
        return (baseline_detection_rate - opt["detection_rate"]) * 100.0
    except KeyError:
        return 0.0


def update(state: SchedulerState, charter: dict, objective: float, gpu_minutes: float) -> SchedulerState:
    budgets = charter["budgets"]
    state.trials_used += 1
    state.gpu_minutes_used += gpu_minutes

    if objective > state.best_objective + IMPROVEMENT_EPSILON:
        state.best_objective = objective
        state.no_improve_count = 0
    else:
        state.no_improve_count += 1

    if state.trials_used >= budgets["max_trials"]:
        state.stopped, state.stop_reason = True, "max_trials reached"
    elif state.gpu_minutes_used >= budgets["gpu_hours_total"] * 60:
        state.stopped, state.stop_reason = True, "gpu budget exhausted"
    elif state.no_improve_count >= budgets["no_improvement_stop"]:
        state.stopped, state.stop_reason = True, "no improvement in consecutive trials"
    return state


def remaining_gpu_minutes(state: SchedulerState, charter: dict) -> float:
    return charter["budgets"]["gpu_hours_total"] * 60 - state.gpu_minutes_used
