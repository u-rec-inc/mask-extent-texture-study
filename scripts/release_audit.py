#!/usr/bin/env python3
"""Audit a working tree or extracted release archive for publication blockers."""

from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import tomllib
from pathlib import Path

import jsonschema
import yaml

REPO = Path(__file__).resolve().parents[1]
REQUIRED = {
    "ARCHIVAL_DEPOSIT.md",
    "PROVENANCE.md",
    "LICENSE",
    "LICENSES/CC-BY-NC-4.0.txt",
    "LICENSE_SCOPE.md",
    "NOTICE",
    "CITATION.cff",
    "COMMERCIAL_USE.md",
    "CONTRIBUTING.md",
    "RESPONSIBLE_USE.md",
    "SECURITY.md",
    "THIRD_PARTY_NOTICES.md",
    "ULTRALYTICS_BOUNDARY.md",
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
        (
            r"(?<![A-Za-z0-9])"
            + "N"
            + "II"
            + r"(?![A-Za-z0-9])"
        ).encode(),
        re.IGNORECASE,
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
    "ARCHIVAL_DEPOSIT.md",
    "README.md",
    "CITATION.md",
    "COMMERCIAL_USE.md",
    "CONTRIBUTING.md",
    "LICENSE_SCOPE.md",
    "PROVENANCE.md",
    "REPRODUCIBILITY.md",
    "RESPONSIBLE_USE.md",
    "SECURITY.md",
    "THIRD_PARTY_NOTICES.md",
    "ULTRALYTICS_BOUNDARY.md",
    "infra/aws/README.md",
}
PUBLIC_RUNTIME_PREFIXES = {
    "agent",
    "datasets",
    "evaluator",
    "experiments",
    "governance",
    "scripts",
    "sweep",
}
FORBIDDEN_RUNTIME_DISTRIBUTIONS = {"ultralytics", "ultralytics-thop"}


def _requirement_name(requirement: str) -> str:
    """Extract a normalized distribution name without importing packaging."""

    name = re.split(r"[<>=!~;\[\s]", requirement.strip(), maxsplit=1)[0]
    return re.sub(r"[-_.]+", "-", name).lower()


def _forbidden_imports(path: Path) -> set[str]:
    """Return prohibited literal imports in a public runtime Python file."""

    try:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    except (SyntaxError, UnicodeDecodeError):
        return set()
    found: set[str] = set()
    for node in ast.walk(tree):
        names: list[str] = []
        if isinstance(node, ast.Import):
            names.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.append(node.module)
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "import_module"
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
        ):
            names.append(node.args[0].value)
        for name in names:
            root = name.split(".", maxsplit=1)[0]
            if _requirement_name(root) in FORBIDDEN_RUNTIME_DISTRIBUTIONS:
                found.add(root)
    return found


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
        if (
            rel.suffix.lower() == ".py"
            and rel.parts
            and rel.parts[0] in PUBLIC_RUNTIME_PREFIXES
        ):
            for imported in sorted(_forbidden_imports(path)):
                errors.append(f"prohibited public runtime import {imported}: {name}")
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

    if "CONTRIBUTING.md" in names:
        contribution_policy = (root / "CONTRIBUTING.md").read_text(encoding="utf-8").lower()
        for marker in (
            "does not currently accept external pull requests",
            "contributor license agreement",
        ):
            if marker not in contribution_policy:
                errors.append(f"external contribution gate missing: {marker}")

    if "COMMERCIAL_USE.md" in names:
        commercial_policy = (root / "COMMERCIAL_USE.md").read_text(encoding="utf-8")
        if "limited to material for which U-Rec Inc. owns" not in commercial_policy:
            errors.append("commercial permission scope is not limited to U-Rec rights")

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

    if "pyproject.toml" in names:
        try:
            project_metadata = tomllib.loads(
                (root / "pyproject.toml").read_text(encoding="utf-8")
            )
        except tomllib.TOMLDecodeError as exc:
            errors.append(f"invalid pyproject.toml: {exc}")
        else:
            project = project_metadata.get("project", {})
            requires_python = project.get("requires-python")
            if requires_python != ">=3.12":
                errors.append(
                    "pyproject.toml requires-python must be >=3.12 for pinned dependencies"
                )
            dependency_groups = [project.get("dependencies", [])]
            dependency_groups.extend(
                project.get("optional-dependencies", {}).values()
            )
            for dependency in (
                item for group in dependency_groups for item in group
            ):
                if _requirement_name(dependency) in FORBIDDEN_RUNTIME_DISTRIBUTIONS:
                    errors.append(
                        "prohibited provider dependency in public package: "
                        f"{dependency}"
                    )

    security_baseline = "requirements/security-baseline.txt"
    if security_baseline in names:
        for line in (root / security_baseline).read_text(encoding="utf-8").splitlines():
            requirement = line.strip()
            if not requirement or requirement.startswith("#"):
                continue
            if _requirement_name(requirement) in FORBIDDEN_RUNTIME_DISTRIBUTIONS:
                errors.append(
                    "prohibited provider dependency in security baseline: "
                    f"{requirement}"
                )

    ci_workflow = ".github/workflows/ci.yml"
    if ci_workflow in names:
        ci_text = (root / ci_workflow).read_text(encoding="utf-8").lower()
        if "ultralytics" in ci_text:
            errors.append("CI must not install or reference the separated provider package")
        if "requirements/research-cu126-legacy.lock" in ci_text:
            errors.append("CI must not install the legacy reproduction environment")

    for provider_config in (
        "evaluator/evaluator_config.yaml",
        "governance/model_allowlist.yaml",
    ):
        if provider_config not in names:
            continue
        config = yaml.safe_load((root / provider_config).read_text(encoding="utf-8"))
        for model in config.get("models", []):
            if str(model.get("id", "")).lower().startswith("yolo") and model.get("enabled"):
                errors.append(
                    "external-provider model must be disabled by default: "
                    f"{model['id']} ({provider_config})"
                )

    verifier = "scripts/fetch_models.py"
    if verifier in names:
        verifier_text = (root / verifier).read_text(encoding="utf-8")
        for marker in ("urllib.request", "urlopen(", 'add_argument("--download"'):
            if marker in verifier_text:
                errors.append(
                    f"model verifier contains prohibited download capability: {marker}"
                )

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
