#!/usr/bin/env python3
"""Materialize a recorded experiment plan and a non-mutating charter copy."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import jsonschema
import yaml

REPO = Path(__file__).resolve().parents[1]
EXPERIMENTS = REPO / "reproducibility" / "experiments.yaml"
SCHEMA = REPO / "agent" / "plan_schema.json"


def find_run(run_id: str) -> tuple[dict, dict, dict]:
    record = yaml.safe_load(EXPERIMENTS.read_text(encoding="utf-8"))
    for group in record["run_groups"]:
        for run in group["runs"]:
            if run["run_id"] == run_id:
                return record, group, run
    raise KeyError(f"run is not recorded: {run_id}")


def build_plan(record: dict, group: dict, run: dict) -> dict:
    original = run.get("original_plan")
    if original:
        plan = json.loads((REPO / original).read_text(encoding="utf-8"))
    else:
        params = record["generator_parameter_sets"][group["generator_params"]]
        plan = {
            "hypothesis_id": run["hypothesis_id"],
            "parent_run_id": group["parent_run_id"],
            "change_summary": (
                f"Reconstructed reproduction plan for {run['run_id']} "
                f"({group['id']}, seed={run['seed']})"
            ),
            "files_to_modify": ["experiments/generator/optimized.py"],
            "expected_metric": "holdout_transfer",
            "falsification_rule": group["falsification_rule"],
            "estimated_gpu_minutes": 25.0,
            "risk_class": "controlled_rgb",
            "experiment": {
                "condition": "optimized",
                "generator": "optimized",
                "generator_params": params,
                "individuals": record["fixed_inputs"]["individuals"],
                "split": record["fixed_inputs"]["split"],
                "seeds": [run["seed"]],
            },
        }
    jsonschema.validate(plan, json.loads(SCHEMA.read_text(encoding="utf-8")))
    return plan


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("run_id")
    parser.add_argument("--plan-out", type=Path, required=True)
    parser.add_argument("--charter-out", type=Path, required=True)
    args = parser.parse_args()

    record, group, run = find_run(args.run_id)
    plan = build_plan(record, group, run)
    charter = yaml.safe_load((REPO / "research_charter.yaml").read_text(encoding="utf-8"))
    charter["paths"]["dataset_manifest"] = group["dataset_manifest"]

    args.plan_out.parent.mkdir(parents=True, exist_ok=True)
    args.charter_out.parent.mkdir(parents=True, exist_ok=True)
    args.plan_out.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    args.charter_out.write_text(
        yaml.safe_dump(charter, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    print(f"plan: {args.plan_out}")
    print(f"charter: {args.charter_out}")
    print(
        f"UREC_CHARTER={args.charter_out} python experiments/runner.py "
        f"--plan {args.plan_out} --out runs/reproductions/{args.run_id}"
    )


if __name__ == "__main__":
    main()
