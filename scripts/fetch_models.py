#!/usr/bin/env python3
"""Verify or explicitly download the non-redistributed YOLO weight files."""

from __future__ import annotations

import argparse
import hashlib
import os
import urllib.request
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


def download(url: str, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_suffix(destination.suffix + ".part")
    if partial.exists():
        partial.unlink()
    try:
        with urllib.request.urlopen(url) as response, partial.open("wb") as output:
            while block := response.read(1024 * 1024):
                output.write(block)
        os.replace(partial, destination)
    finally:
        if partial.exists():
            partial.unlink()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--accept-third-party-licenses", action="store_true")
    parser.add_argument("--allow-missing", action="store_true")
    parser.add_argument("--models", nargs="*", default=["yolo26n", "yolov8n"])
    args = parser.parse_args()
    if args.download and not args.accept_third_party_licenses:
        raise SystemExit(
            "Downloading requires --accept-third-party-licenses after reviewing "
            "THIRD_PARTY_NOTICES.md"
        )

    specs = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))["models"]
    failures = []
    for model_id in args.models:
        if model_id not in specs:
            failures.append(f"unknown model: {model_id}")
            continue
        spec = specs[model_id]
        if "local_path" not in spec:
            failures.append(f"{model_id}: managed by its library cache, no local_path")
            continue
        path = REPO / spec["local_path"]
        if not path.exists() and args.download:
            print(f"downloading {model_id} from {spec['source_url']}")
            download(spec["source_url"], path)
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
