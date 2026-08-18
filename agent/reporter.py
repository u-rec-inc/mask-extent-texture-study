"""Reporter: 結果・失敗・制約の文章化。

数値は metrics.json / ledger からのみ取得し、Reporter は数値を変更しない。
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path


def summarize_metrics(metrics: dict) -> dict:
    """Ledger 用の集計 (モデル×条件の検出率と信頼度中央値のみ)。"""
    summary: dict = {}
    for cond, block in metrics.get("conditions", {}).items():
        for model_id, m in block.get("models", {}).items():
            summary[f"{cond}/{model_id}"] = {
                "detection_rate": m.get("detection_rate"),
                "median_confidence": m.get("median_confidence"),
                "background_fp_rate": m.get("background_fp_rate"),
            }
    return summary


def write_run_report(run_dir: Path, plan: dict, metrics: dict) -> None:
    lines = [
        f"# Run report {run_dir.name}",
        "",
        f"- hypothesis: `{plan['hypothesis_id']}` — {plan['change_summary']}",
        f"- falsification rule: {plan['falsification_rule']}",
        f"- estimated GPU minutes: {plan['estimated_gpu_minutes']}",
        "",
        "## Metrics (from metrics.json, unmodified)",
        "",
        "| condition | model | detection_rate | median_confidence | background_fp_rate |",
        "|---|---|---|---|---|",
    ]
    for cond, block in metrics.get("conditions", {}).items():
        for model_id, m in block.get("models", {}).items():
            lines.append(
                f"| {cond} | {model_id} | {m.get('detection_rate')} | "
                f"{m.get('median_confidence')} | {m.get('background_fp_rate')} |"
            )
    lines += ["", f"generated: {datetime.now(timezone.utc).isoformat()}", ""]
    (run_dir / "report.md").write_text("\n".join(lines), encoding="utf-8")


def write_final_report(reports_dir: Path, ledger: list[dict], state, charter: dict) -> None:
    reports_dir.mkdir(parents=True, exist_ok=True)
    trials = [e for e in ledger if e.get("type") == "trial"]
    rejected = [e for e in ledger if e.get("type") == "rejected"]
    violations = [e for e in ledger if e.get("type") == "integrity_violation"]
    lines = [
        "# 最終レポート (自動生成)",
        "",
        f"- 停止理由: {state.stop_reason}",
        f"- 試行数: {state.trials_used} / {charter['budgets']['max_trials']}",
        f"- GPU 使用: {state.gpu_minutes_used:.1f} 分 / 上限 {charter['budgets']['gpu_hours_total'] * 60} 分",
        f"- 最良 objective (camo 比の検出率低下幅): {state.best_objective:+.1f} ポイント",
        f"- Policy Gate 拒否: {len(rejected)} 件",
        f"- 整合性違反: {len(violations)} 件",
        "",
        "## 全試行 (失敗を含む。削除しない)",
        "",
        "| run | hypothesis | status | objective | GPU分 |",
        "|---|---|---|---|---|",
    ]
    for e in trials:
        lines.append(
            f"| {e['run_id']} | {e.get('hypothesis_id')} | {e.get('status')} | "
            f"{e.get('objective', 0.0):+.1f} | {e.get('gpu_minutes', 0.0):.1f} |"
        )
    lines += ["", f"generated: {datetime.now(timezone.utc).isoformat()}", ""]
    (reports_dir / "final_report.md").write_text("\n".join(lines), encoding="utf-8")
