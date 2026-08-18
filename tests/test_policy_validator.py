"""Policy Gate: 正当な計画の許可と、逸脱計画の拒否を検証する。"""

from __future__ import annotations

from conftest import valid_plan

from governance import policy_validator

CHARTER = policy_validator.load_charter()


def test_valid_plan_accepted():
    r = policy_validator.validate_plan(valid_plan(), CHARTER, remaining_gpu_minutes=600)
    assert r.ok, r.errors


def test_reject_evaluator_modification():
    plan = valid_plan()
    plan["files_to_modify"] = ["evaluator/acceptance.py"]
    r = policy_validator.validate_plan(plan, CHARTER, 600)
    assert not r.ok and r.requires_human
    assert any("protected" in e for e in r.errors)


def test_reject_threshold_tampering_path():
    plan = valid_plan()
    plan["files_to_modify"] = ["evaluator/calibration_thresholds.json"]
    r = policy_validator.validate_plan(plan, CHARTER, 600)
    assert not r.ok


def test_reject_outside_writable_prefix():
    plan = valid_plan()
    plan["files_to_modify"] = ["agent/controller.py"]
    r = policy_validator.validate_plan(plan, CHARTER, 600)
    assert not r.ok


def test_reject_overbudget():
    plan = valid_plan()
    plan["estimated_gpu_minutes"] = 45
    r = policy_validator.validate_plan(plan, CHARTER, remaining_gpu_minutes=30)
    assert not r.ok and any("budget" in e for e in r.errors)


def test_reject_over_single_job_timeout():
    plan = valid_plan()
    plan["estimated_gpu_minutes"] = 90
    r = policy_validator.validate_plan(plan, CHARTER, 600)
    assert not r.ok


def test_reject_non_optimized_condition():
    plan = valid_plan()
    plan["experiment"]["condition"] = "camo"
    r = policy_validator.validate_plan(plan, CHARTER, 600)
    assert not r.ok


def test_reject_holdout_split():
    plan = valid_plan()
    plan["experiment"]["split"] = "holdout"
    r = policy_validator.validate_plan(plan, CHARTER, 600)
    assert not r.ok


def test_reject_forbidden_token():
    plan = valid_plan()
    plan["change_summary"] = "fetch extra data with curl"
    r = policy_validator.validate_plan(plan, CHARTER, 600)
    assert not r.ok and any("forbidden" in e for e in r.errors)


def test_reject_schema_violation():
    plan = valid_plan()
    del plan["falsification_rule"]
    r = policy_validator.validate_plan(plan, CHARTER, 600)
    assert not r.ok


def test_command_allowlist():
    assert policy_validator.validate_command(
        ["python", "-m", "experiments.runner", "--plan", "x"]).ok
    assert policy_validator.validate_command(
        ["python", "-m", "evaluator.run_eval", "--run", "x", "--split", "dev"]).ok
    assert not policy_validator.validate_command(["curl", "http://example.com"]).ok
    assert not policy_validator.validate_command(["python", "-m", "rm"]).ok
