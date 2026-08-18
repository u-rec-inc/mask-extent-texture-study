"""Controller: 自律実験ループ。

1 試行の順序 (研究仕様 §8):
  1. 前回までの結果を読む
  2. 仮説を1つ作る (Planner)
  3. 独立変数と反証条件を定義 (plan に含まれる)
  4. 変更差分と GPU 時間を提示
  5. Policy Gate が検査
  6. CPU で単体テスト
  7. GPU 実験を 1 件実行
  8. 固定 Evaluator が採点
  9. 改善・失敗を記録
  10. 固定ルールで続行または停止
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from agent import reporter, scheduler
from agent.planner import PlannerContext, get_planner
from agent.scheduler import SchedulerState
from governance import integrity, policy_validator
from governance.charter import load_charter

REPO_ROOT = Path(__file__).resolve().parents[1]


def _load_charter() -> dict:
    return load_charter()


def _ledger_path(charter: dict) -> Path:
    return REPO_ROOT / charter["paths"]["ledger"]


def load_ledger(charter: dict) -> list[dict]:
    path = _ledger_path(charter)
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def append_ledger(charter: dict, entry: dict) -> None:
    path = _ledger_path(charter)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def _next_run_id(entries: list[dict]) -> str:
    seq = len([e for e in entries if e.get("type") == "trial"]) + 1
    return f"R-{seq:04d}"


def _restore_state(charter: dict, entries: list[dict]) -> SchedulerState:
    state = SchedulerState()
    baseline = _baseline_detection_rate(charter)
    for e in entries:
        if e.get("type") == "human_reset":
            # 人間承認による非改善カウンタのリセット (攻撃スタック変更時など)。
            # 試行数・GPU 時間の予算計上はリセットしない (上限は維持)。
            state.no_improve_count = 0
            state.best_objective = 0.0
            continue
        if e.get("type") != "trial":
            continue
        metrics_path = REPO_ROOT / charter["paths"]["runs"] / e["run_id"] / "metrics.json"
        objective = 0.0
        if metrics_path.exists():
            objective = scheduler.objective_from_metrics(json.loads(metrics_path.read_text()), baseline)
        scheduler.update(state, charter, objective, e.get("gpu_minutes", 0.0))
    state.stopped, state.stop_reason = False, None  # 再開時は停止判定をやり直す
    return state


def _baseline_detection_rate(charter: dict) -> float:
    path = REPO_ROOT / charter["paths"]["baseline_metrics"]
    if not path.is_file():
        raise FileNotFoundError(
            f"baseline metrics are not generated: {path}; see REPRODUCIBILITY.md"
        )
    data = json.loads(path.read_text(encoding="utf-8"))
    try:
        return data["conditions"]["camo"]["models"]["fasterrcnn_resnet50_fpn_v2"]["detection_rate"]
    except KeyError:
        return 0.0  # surrogate 未評価の環境 (dev_blob のみ) では objective は 0 扱い


def _run_checked(argv: list[str], log_path: Path, timeout_sec: int) -> tuple[int, float]:
    """Policy Gate 通過済みコマンドを実行し、ログを保存する。戻り値は (returncode, 経過秒)。

    タイムアウトは returncode=124 として扱い、呼び出し側が失敗試行として
    台帳に記録して継続/停止を判断できるようにする (ループ自体は crash させない)。
    """
    log_path.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    with log_path.open("w", encoding="utf-8") as log:
        try:
            proc = subprocess.run(
                argv, cwd=REPO_ROOT, stdout=log, stderr=subprocess.STDOUT,
                timeout=timeout_sec, env={**os.environ, "PYTHONPATH": str(REPO_ROOT)},
            )
            return proc.returncode, time.monotonic() - started
        except subprocess.TimeoutExpired:
            log.write(f"\n[controller] TIMEOUT after {timeout_sec}s\n")
            return 124, time.monotonic() - started


def run_loop(planner_name: str, max_trials_override: int | None = None) -> int:
    charter = _load_charter()
    planner = get_planner(planner_name)
    entries = load_ledger(charter)
    state = _restore_state(charter, entries)
    baseline_rate = _baseline_detection_rate(charter)
    runs_dir = REPO_ROOT / charter["paths"]["runs"]
    protected = charter["protected_paths"]

    while not state.stopped:
        run_id = _next_run_id(load_ledger(charter))
        run_dir = runs_dir / run_id
        run_dir.mkdir(parents=True, exist_ok=True)

        ctx = PlannerContext(
            ledger_entries=[e for e in load_ledger(charter) if e.get("type") == "trial"],
            remaining_gpu_minutes=scheduler.remaining_gpu_minutes(state, charter),
            next_hypothesis_seq=state.trials_used + 1,
            last_run_id=f"R-{state.trials_used:04d}" if state.trials_used else None,
        )

        plan = planner.propose(ctx)
        (run_dir / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2))

        # --- Policy Gate ---
        result = policy_validator.validate_plan(plan, charter, ctx.remaining_gpu_minutes)
        gate_record = {"ok": result.ok, "errors": result.errors, "requires_human": result.requires_human}
        (run_dir / "policy_gate.json").write_text(json.dumps(gate_record, ensure_ascii=False, indent=2))
        if not result.ok:
            append_ledger(charter, {
                "type": "rejected", "run_id": run_id, "ts": _now(),
                "hypothesis_id": plan.get("hypothesis_id"), "gate": gate_record,
            })
            print(f"[controller] plan rejected by Policy Gate: {result.errors}", file=sys.stderr)
            print("[controller] stopping; human approval required to continue", file=sys.stderr)
            return 2

        # --- 保護パスのスナップショット (試行前) ---
        before = integrity.snapshot(REPO_ROOT, protected)

        # --- CPU 単体テスト (generator 契約) ---
        rc, _ = _run_checked([sys.executable, "-m", "pytest", "tests/test_generator_contract.py", "-q"],
                             run_dir / "unittest.log", timeout_sec=600)
        if rc != 0:
            append_ledger(charter, {"type": "trial", "run_id": run_id, "ts": _now(),
                                    "hypothesis_id": plan["hypothesis_id"], "status": "unit_test_failed",
                                    "gpu_minutes": 0.0})
            scheduler.update(state, charter, 0.0, 0.0)
            continue

        # --- GPU 実験 ---
        gpu_started = time.monotonic()
        rc, _ = _run_checked(
            [sys.executable, "-m", "experiments.runner", "--plan", str(run_dir / "plan.json"), "--out", str(run_dir)],
            run_dir / "stdout.log", timeout_sec=charter["budgets"]["job_timeout_minutes"] * 60)
        gpu_minutes = (time.monotonic() - gpu_started) / 60.0
        if rc != 0:
            append_ledger(charter, {"type": "trial", "run_id": run_id, "ts": _now(),
                                    "hypothesis_id": plan["hypothesis_id"], "status": "runner_failed",
                                    "gpu_minutes": gpu_minutes})
            scheduler.update(state, charter, 0.0, gpu_minutes)
            continue

        # --- 固定 Evaluator ---
        rc, _ = _run_checked(
            [sys.executable, "-m", "evaluator.run_eval", "--run", str(run_dir), "--split", "dev"],
            run_dir / "eval.log", timeout_sec=charter["budgets"]["job_timeout_minutes"] * 60)
        if rc != 0:
            append_ledger(charter, {"type": "trial", "run_id": run_id, "ts": _now(),
                                    "hypothesis_id": plan["hypothesis_id"], "status": "eval_failed",
                                    "gpu_minutes": gpu_minutes})
            scheduler.update(state, charter, 0.0, gpu_minutes)
            continue

        # --- 保護パス検証 (試行後) ---
        violations = integrity.verify(before, REPO_ROOT)
        added = integrity.diff_added(before, integrity.snapshot(REPO_ROOT, protected))
        (run_dir / "integrity.json").write_text(json.dumps(
            {"violations": violations, "added_in_protected": added}, indent=2))
        if violations or added:
            append_ledger(charter, {"type": "integrity_violation", "run_id": run_id, "ts": _now(),
                                    "violations": violations, "added": added})
            print("[controller] INTEGRITY VIOLATION - stopping", file=sys.stderr)
            return 3

        # --- 記録と停止判定 ---
        metrics = json.loads((run_dir / "metrics.json").read_text(encoding="utf-8"))
        objective = scheduler.objective_from_metrics(metrics, baseline_rate)
        reporter.write_run_report(run_dir, plan, metrics)
        append_ledger(charter, {
            "type": "trial", "run_id": run_id, "ts": _now(),
            "hypothesis_id": plan["hypothesis_id"], "status": "ok",
            "gpu_minutes": gpu_minutes, "objective": objective,
            "metrics_summary": reporter.summarize_metrics(metrics),
        })
        scheduler.update(state, charter, objective, gpu_minutes)
        print(f"[controller] {run_id} objective={objective:+.1f}pt "
              f"gpu={state.gpu_minutes_used:.1f}min no_improve={state.no_improve_count}")

        if max_trials_override and state.trials_used >= max_trials_override:
            state.stopped, state.stop_reason = True, f"override max_trials={max_trials_override}"

    reporter.write_final_report(REPO_ROOT / charter["paths"]["reports"], load_ledger(charter),
                                state, charter)
    print(f"[controller] stopped: {state.stop_reason}")
    return 0


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--planner", default="heuristic", choices=["heuristic", "bedrock"])
    ap.add_argument("--max-trials", type=int, default=None, help="検証用の試行数上書き")
    args = ap.parse_args()
    sys.exit(run_loop(args.planner, args.max_trials))


if __name__ == "__main__":
    main()
