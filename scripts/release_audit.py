#!/usr/bin/env python3
"""Audit a working tree or extracted release archive for publication blockers."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path

import jsonschema
import yaml

REPO = Path(__file__).resolve().parents[1]
REQUIRED = {
    "LICENSE",
    "LICENSES/CC-BY-NC-4.0.txt",
    "LICENSE_SCOPE.md",
    "NOTICE",
    "CITATION.cff",
    "RESPONSIBLE_USE.md",
    "SECURITY.md",
    "THIRD_PARTY_NOTICES.md",
    "REPRODUCIBILITY.md",
    "requirements/research-cu126-legacy.lock",
    "requirements/security-baseline.txt",
    "reproducibility/models.yaml",
    "reproducibility/datasets.yaml",
    "reproducibility/environment.yaml",
    "reproducibility/experiments.yaml",
}
FORBIDDEN_PREFIXES = (
    "archive/",
    "build/",
    "final_eval/",
    "final_eval_ens/",
    "final_eval_v1/",
    "final_eval_v1xl/",
    "models/",
    "ledger/",
    "paper/",
    "reports/",
    "research_artifacts/",
    "runs/",
    "datasets/coco_raw/",
)
WEIGHT_SUFFIXES = {".pt", ".pth", ".onnx", ".safetensors", ".engine"}
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}
TEXT_SUFFIXES = {
    "", ".cfg", ".cff", ".csv", ".ini", ".json", ".md", ".py", ".sh",
    ".lock", ".tex", ".toml", ".txt", ".yaml", ".yml",
}
SECRET_PATTERNS = {
    "private key": re.compile(("-----BEGIN " + r"(?:RSA |EC |OPENSSH )?" + "PRIVATE KEY-----").encode()),
    "AWS access key": re.compile((("AK" + "IA") + r"[0-9A-Z]{16}").encode()),
    "GitHub token": re.compile((("gh" + "p_") + r"[A-Za-z0-9]{30,}").encode()),
    "OpenAI-style token": re.compile(
        (r"(?<![A-Za-z0-9])" + ("s" + "k-") + r"[A-Za-z0-9_-]{20,}").encode()
    ),
    "Slack token": re.compile((("xo" + "xb-") + r"[A-Za-z0-9-]{20,}").encode()),
}
PROHIBITED_PUBLIC_REFERENCES = {
    "unrelated institution acronym": re.compile(
        (r"\b" + "N" + "II" + r"\b").encode(), re.IGNORECASE
    ),
    "unrelated institution name": re.compile(
        ("国立" + "情報学" + "研究所").encode("utf-8")
    ),
}
ACTIVE_RUNTIME_FILES = {
    ".github/workflows/ci.yml",
    "CONTRIBUTING.md",
    "README.md",
    "pyproject.toml",
}
UNSUPPORTED_RUNTIME_PINS = {
    "setuptools==78.1.0",
    "torch==2.7.1",
    "torchvision==0.22.1",
    "transformers==4.49.0",
}
BILINGUAL_PUBLIC_DOCS = {
    "README.md",
    "CITATION.md",
    "COMMERCIAL_USE.md",
    "CONTRIBUTING.md",
    "LICENSE_SCOPE.md",
    "REPRODUCIBILITY.md",
    "RESPONSIBLE_USE.md",
    "SECURITY.md",
    "THIRD_PARTY_NOTICES.md",
    "infra/aws/README.md",
}


def relative_files(root: Path) -> list[Path]:
    if (root / ".git").is_dir():
        result = subprocess.run(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
            cwd=root,
            check=True,
            capture_output=True,
        )
        paths = [Path(p.decode()) for p in result.stdout.split(b"\0") if p]
        return [path for path in paths if (root / path).is_file()]
    ignored = {".git", ".venv", ".pytest_cache", "__pycache__", "dist"}
    return sorted(
        p.relative_to(root)
        for p in root.rglob("*")
        if p.is_file() and not any(part in ignored for part in p.relative_to(root).parts)
    )


def audit(root: Path) -> list[str]:
    errors: list[str] = []
    files = relative_files(root)
    names = {p.as_posix() for p in files}

    for required in sorted(REQUIRED - names):
        errors.append(f"required file missing: {required}")

    for rel in files:
        name = rel.as_posix()
        if name.startswith(FORBIDDEN_PREFIXES):
            errors.append(f"forbidden release path: {name}")
        if any(part.endswith(".egg-info") for part in rel.parts):
            errors.append(f"build metadata included: {name}")
        if re.match(r"^datasets/[^/]+/(?:data|composites)/", name):
            errors.append(f"generated dataset payload included: {name}")
        if {"composites", "patterns", "patterns_meta"}.intersection(rel.parts):
            errors.append(f"generated image tree included: {name}")
        if name.startswith("sweep/") and rel.suffix.lower() != ".py":
            errors.append(f"generated analysis artifact included: {name}")
        if name.startswith("evaluator/baseline_metrics") or name == "evaluator/calibration_thresholds.json":
            errors.append(f"generated evaluator metric included: {name}")
        if rel.suffix.lower() in WEIGHT_SUFFIXES:
            errors.append(f"model weight included: {name}")
        if rel.suffix.lower() in IMAGE_SUFFIXES:
            errors.append(f"image included in code-only release: {name}")
        if rel.suffix.lower() == ".pdf":
            errors.append(f"PDF included in code-only release: {name}")
        if rel.suffix.lower() == ".log":
            errors.append(f"log included in code-only release: {name}")
        if name == "PUBLIC_RELEASE_AUDIT.md":
            errors.append("internal publication audit included")

        path = root / rel
        if rel.suffix.lower() in TEXT_SUFFIXES and path.stat().st_size <= 2_000_000:
            data = path.read_bytes()
            for label, pattern in SECRET_PATTERNS.items():
                if pattern.search(data):
                    errors.append(f"possible {label}: {name}")
            for label, pattern in PROHIBITED_PUBLIC_REFERENCES.items():
                if pattern.search(data):
                    errors.append(f"prohibited {label}: {name}")
            if name in ACTIVE_RUNTIME_FILES:
                text = data.decode("utf-8")
                for pin in sorted(UNSUPPORTED_RUNTIME_PINS):
                    if pin in text:
                        errors.append(f"unsupported active runtime pin {pin}: {name}")

    if "NOTICE" in names:
        notices = [
            line for line in (root / "NOTICE").read_text(encoding="utf-8").splitlines()
            if line.startswith("Required Notice:")
        ]
        if len(notices) < 3:
            errors.append("NOTICE must contain the required attribution lines")

    for name in sorted(BILINGUAL_PUBLIC_DOCS & names):
        text = (root / name).read_text(encoding="utf-8")
        english_marker = "English (primary)"
        japanese_marker = "# 日本語\n"
        if english_marker not in text or japanese_marker not in text:
            errors.append(f"public document is not bilingual: {name}")
        elif text.index(english_marker) > text.index(japanese_marker):
            errors.append(f"public document is not English-first: {name}")

    if "LICENSE" in names and not (root / "LICENSE").read_text(encoding="utf-8").startswith(
        "# PolyForm Noncommercial License 1.0.0"
    ):
        errors.append("unexpected root LICENSE")

    legacy_lock = "requirements/research-cu126-legacy.lock"
    if legacy_lock in names:
        legacy_text = (root / legacy_lock).read_text(encoding="utf-8")
        for marker in (
            "LEGACY REPRODUCTION ENVIRONMENT",
            "known security advisories",
            "network-disabled",
        ):
            if marker not in legacy_text:
                errors.append(f"legacy dependency lock missing warning: {marker}")

    if "CITATION.cff" in names:
        citation = yaml.safe_load((root / "CITATION.cff").read_text(encoding="utf-8"))
        for key in ("cff-version", "message", "title", "authors"):
            if key not in citation:
                errors.append(f"CITATION.cff missing {key}")
        if citation.get("license") != "PolyForm-Noncommercial-1.0.0":
            errors.append("CITATION.cff license does not match software license")

    if "reproducibility/models.yaml" in names:
        model_data = yaml.safe_load(
            (root / "reproducibility/models.yaml").read_text(encoding="utf-8")
        )
        for model_id, spec in model_data.get("models", {}).items():
            hashes = [spec.get("sha256")] + [f.get("sha256") for f in spec.get("files", [])]
            for value in [h for h in hashes if h is not None]:
                if not re.fullmatch(r"[0-9a-f]{64}", value):
                    errors.append(f"invalid model SHA-256: {model_id}")
            local_path = spec.get("local_path")
            if local_path and local_path in names:
                errors.append(f"non-redistributed model is present: {local_path}")

    if "reproducibility/experiments.yaml" in names:
        experiments = yaml.safe_load(
            (root / "reproducibility/experiments.yaml").read_text(encoding="utf-8")
        )
        seen_runs: set[str] = set()
        plan_schema = json.loads((root / "agent/plan_schema.json").read_text(encoding="utf-8"))
        for group in experiments.get("run_groups", []):
            manifest_path = root / group["dataset_manifest"]
            if not manifest_path.is_file():
                errors.append(f"dataset manifest missing: {group['id']}")
                continue
            if group["generator_params"] not in experiments["generator_parameter_sets"]:
                errors.append(f"unknown generator parameter set: {group['id']}")
                continue
            for run in group["runs"]:
                run_id = run["run_id"]
                if run_id in seen_runs:
                    errors.append(f"duplicate recorded run: {run_id}")
                seen_runs.add(run_id)
                original = run.get("original_plan")
                if original:
                    relative = Path(original)
                    if relative.is_absolute() or ".." in relative.parts:
                        errors.append(f"unsafe example plan path: {run_id}")
                        continue
                    plan_path = root / relative
                    if not plan_path.is_file():
                        errors.append(f"example plan missing: {run_id}")
                        continue
                    plan = json.loads(plan_path.read_text(encoding="utf-8"))
                else:
                    params = experiments["generator_parameter_sets"][group["generator_params"]]
                    plan = {
                        "hypothesis_id": run["hypothesis_id"],
                        "parent_run_id": group["parent_run_id"],
                        "change_summary": (
                            f"Reconstructed reproduction plan for {run_id} "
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
                            "individuals": experiments["fixed_inputs"]["individuals"],
                            "split": experiments["fixed_inputs"]["split"],
                            "seeds": [run["seed"]],
                        },
                    }
                try:
                    jsonschema.validate(plan, plan_schema)
                except jsonschema.ValidationError as exc:
                    errors.append(f"invalid experiment plan {run_id}: {exc.message}")
                if plan.get("experiment", {}).get("seeds") != [run["seed"]]:
                    errors.append(f"seed mismatch in experiment plan: {run_id}")

    return errors


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=REPO)
    args = parser.parse_args()
    root = args.root.resolve()
    errors = audit(root)
    if errors:
        for error in errors:
            print(f"ERROR {error}")
        raise SystemExit(f"release audit failed with {len(errors)} error(s)")
    print(f"release audit passed: {len(relative_files(root))} files checked")


if __name__ == "__main__":
    main()
