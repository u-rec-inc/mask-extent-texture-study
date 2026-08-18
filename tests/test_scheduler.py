"""固定停止ルールのテスト。"""

from __future__ import annotations

from agent.scheduler import SchedulerState, remaining_gpu_minutes, update

CHARTER = {"budgets": {"max_trials": 12, "no_improvement_stop": 4,
                       "gpu_hours_total": 10, "job_timeout_minutes": 60}}


def test_stops_at_max_trials():
    s = SchedulerState()
    for _ in range(12):
        update(s, CHARTER, objective=50.0, gpu_minutes=10)  # 毎回改善しても
    assert s.stopped and "max_trials" in s.stop_reason


def test_stops_on_no_improvement():
    s = SchedulerState()
    update(s, CHARTER, objective=30.0, gpu_minutes=10)
    for _ in range(4):
        update(s, CHARTER, objective=29.0, gpu_minutes=10)  # 改善なし
    assert s.stopped and "no improvement" in s.stop_reason


def test_improvement_resets_counter():
    s = SchedulerState()
    update(s, CHARTER, objective=30.0, gpu_minutes=10)
    update(s, CHARTER, objective=29.0, gpu_minutes=10)
    update(s, CHARTER, objective=40.0, gpu_minutes=10)  # 改善
    assert s.no_improve_count == 0 and not s.stopped


def test_stops_on_gpu_budget():
    s = SchedulerState()
    update(s, CHARTER, objective=50.0, gpu_minutes=600.0)
    assert s.stopped and "gpu budget" in s.stop_reason


def test_remaining_budget():
    s = SchedulerState(gpu_minutes_used=120.0)
    assert remaining_gpu_minutes(s, CHARTER) == 480.0
