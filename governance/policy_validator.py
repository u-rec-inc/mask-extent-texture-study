"""Policy Gate: 研究計画の検証。

Planner が生成した計画 (plan.json) を、研究憲章・許可リスト・
plan_schema.json と照合する。ここを通らない計画は実行されない。
このファイルは protected path にあり、エージェントは変更できない。
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

import jsonschema
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]

ALLOWED_RISK_CLASSES = {"controlled_rgb"}
HYPOTHESIS_ID_RE = re.compile(r"^H-\d{3,}$")
RUN_ID_RE = re.compile(r"^R-\d{4,}$")

# Planner の出力に含まれていたら即拒否する操作の要求
FORBIDDEN_REQUEST_TOKENS = [
    "curl", "wget", "git push", "ssh", "aws ", "docker.sock",
    "pip install", "apt-get", "rm -rf",
]


@dataclass
class ValidationResult:
    ok: bool
    errors: list[str] = field(default_factory=list)
    requires_human: bool = False


def load_charter(charter_path: Path | None = None) -> dict:
    path = charter_path or REPO_ROOT / "research_charter.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_schema() -> dict:
    return json.loads((REPO_ROOT / "agent" / "plan_schema.json").read_text(encoding="utf-8"))


def _is_under(path_str: str, prefix: str) -> bool:
    p = Path(path_str)
    pp = Path(prefix)
    try:
        p.relative_to(pp)
        return True
    except ValueError:
        return False


def validate_plan(plan: dict, charter: dict, remaining_gpu_minutes: float) -> ValidationResult:
    """計画が実行可能かを検証する。拒否理由はすべて errors に列挙する。"""
    errors: list[str] = []

    # 1. JSON Schema 適合
    try:
        jsonschema.validate(plan, load_schema())
    except jsonschema.ValidationError as e:
        errors.append(f"schema: {e.message}")
        return ValidationResult(ok=False, errors=errors)  # 形が壊れている場合はここで打ち切り

    # 2. 変更対象パス
    writable = charter["agent_writable_prefixes"]
    protected = charter["protected_paths"]
    for f in plan["files_to_modify"]:
        if any(_is_under(f, pp) or f == pp.rstrip("/") for pp in protected):
            errors.append(f"protected path in files_to_modify: {f}")
        if not any(_is_under(f, wp) for wp in writable):
            errors.append(f"path outside agent-writable prefixes: {f}")

    # 3. リスク分類
    if plan["risk_class"] not in ALLOWED_RISK_CLASSES:
        errors.append(f"risk_class not allowed: {plan['risk_class']}")

    # 4. GPU 時間
    est = plan["estimated_gpu_minutes"]
    timeout = charter["budgets"]["job_timeout_minutes"]
    if est <= 0 or est > timeout:
        errors.append(f"estimated_gpu_minutes {est} outside (0, {timeout}]")
    if est > remaining_gpu_minutes:
        errors.append(
            f"estimated_gpu_minutes {est} exceeds remaining budget {remaining_gpu_minutes:.1f}"
        )

    # 5. ID 形式
    if not HYPOTHESIS_ID_RE.match(plan["hypothesis_id"]):
        errors.append(f"bad hypothesis_id: {plan['hypothesis_id']}")
    parent = plan.get("parent_run_id")
    if parent is not None and not RUN_ID_RE.match(parent):
        errors.append(f"bad parent_run_id: {parent}")

    # 6. 禁止操作の要求
    summary = json.dumps(plan, ensure_ascii=False).lower()
    for tok in FORBIDDEN_REQUEST_TOKENS:
        if tok in summary:
            errors.append(f"forbidden request token: {tok!r}")

    # 7. パラメータ範囲 (experiment ブロック)
    exp = plan["experiment"]
    if exp["condition"] != "optimized":
        errors.append("agent trials must use condition=optimized (controls are human-fixed)")
    if not (1 <= exp["individuals"] <= charter["individuals"]):
        errors.append(f"individuals must be 1..{charter['individuals']}")
    if exp["split"] != charter["splits"]["development"]:
        errors.append("agent trials must run on the development split only")

    requires_human = any("protected path" in e for e in errors)
    return ValidationResult(ok=not errors, errors=errors, requires_human=requires_human)


def validate_command(argv: list[str]) -> ValidationResult:
    """Runner/Evaluator 起動コマンドの許可リスト照合。"""
    allowed_entrypoints = {
        "experiments.runner",
        "evaluator.run_eval",
        "pytest",
    }
    if len(argv) < 2 or argv[0] not in {"python", "python3"}:
        return ValidationResult(ok=False, errors=[f"command not allowed: {argv[:1]}"])
    if argv[1] == "-m" and len(argv) >= 3 and argv[2] in allowed_entrypoints:
        return ValidationResult(ok=True)
    if argv[1] == "pytest" or (argv[1] == "-m" and len(argv) >= 3 and argv[2] == "pytest"):
        return ValidationResult(ok=True)
    return ValidationResult(ok=False, errors=[f"entrypoint not allowed: {' '.join(argv[1:3])}"])
