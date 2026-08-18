#!/usr/bin/env python3
"""Download and safely extract the COCO 2017 inputs after explicit consent."""

from __future__ import annotations

import argparse
import hashlib
import os
import urllib.request
import zipfile
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
RAW = REPO / "datasets" / "coco_raw"
MANIFEST = REPO / "reproducibility" / "datasets.yaml"


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def fetch(url: str, destination: Path) -> None:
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


def safe_extract(archive: Path, destination: Path) -> None:
    root = destination.resolve()
    with zipfile.ZipFile(archive) as bundle:
        for member in bundle.infolist():
            target = (destination / member.filename).resolve()
            if not target.is_relative_to(root):
                raise ValueError(f"unsafe ZIP member: {member.filename}")
        bundle.extractall(destination)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--accept-terms", action="store_true")
    parser.add_argument("--download-only", action="store_true")
    args = parser.parse_args()
    if not args.accept_terms:
        raise SystemExit(
            "Review https://cocodataset.org/#termsofuse and rerun with --accept-terms"
        )

    sources = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))["source_archives"]
    for name, spec in sources.items():
        filename = Path(spec["url"]).name
        archive = RAW / filename
        if not archive.exists():
            print(f"downloading {name}: {spec['url']}")
            fetch(spec["url"], archive)
        actual = file_sha256(archive)
        if actual != spec["sha256"] or archive.stat().st_size != spec["size_bytes"]:
            raise SystemExit(f"archive verification failed: {archive}")
        print(f"OK {filename} {actual}")
        if not args.download_only:
            safe_extract(archive, RAW)
            print(f"extracted {filename}")


if __name__ == "__main__":
    main()
