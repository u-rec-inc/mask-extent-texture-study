#!/usr/bin/env python3
"""Verify locally supplied, non-redistributed model files.

Despite the historical filename, this command performs no network access and
has no download mode. Acquisition and license review are deliberately outside
the public package boundary; see ULTRALYTICS_BOUNDARY.md.
"""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
MANIFEST = REPO / "reproducibility" / "models.yaml"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Verify model files that the user has already obtained"
    )
    parser.add_argument("--allow-missing", action="store_true")
    parser.add_argument("--models", nargs="*", default=["yolo26n", "yolov8n"])
    args = parser.parse_args()

    specs = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))["models"]
    failures = []
    for model_id in args.models:
        if model_id not in specs:
            failures.append(f"unknown model: {model_id}")
            continue
        spec = specs[model_id]
        if "local_path" not in spec:
            failures.append(f"{model_id}: managed externally, no local_path to verify")
            continue
        path = REPO / spec["local_path"]
        if not path.exists():
            failures.append(f"{model_id}: missing {path.relative_to(REPO)}")
            continue
        actual = sha256(path)
        if actual != spec["sha256"]:
            failures.append(f"{model_id}: SHA-256 mismatch ({actual})")
            continue
        if path.stat().st_size != spec["size_bytes"]:
            failures.append(f"{model_id}: size mismatch")
            continue
        print(f"OK {model_id} {actual}")

    if failures:
        for failure in failures:
            print(f"ERROR {failure}")
        if not args.allow_missing:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
