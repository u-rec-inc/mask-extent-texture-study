#!/usr/bin/env python3
"""Create and audit a source-only release archive from a clean Git commit."""

from __future__ import annotations

import argparse
import hashlib
import os
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def run(*argv: str, cwd: Path = REPO, capture: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(argv, cwd=cwd, check=True, text=True, capture_output=capture)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    status = run("git", "status", "--porcelain", "--untracked-files=all", capture=True).stdout
    if status:
        raise SystemExit("refusing release from a dirty tree; commit the reviewed changes first")
    commit = run("git", "rev-parse", "HEAD", capture=True).stdout.strip()
    output = args.output or REPO / "dist" / f"mask-extent-texture-study-{commit[:12]}.tar.gz"
    output = output.resolve()
    if output.exists() or output.with_suffix(output.suffix + ".sha256").exists():
        raise SystemExit(f"output already exists: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)

    prefix = f"mask-extent-texture-study-{commit[:12]}"
    with tempfile.TemporaryDirectory(prefix="urec-release-") as temp_name:
        temp = Path(temp_name)
        candidate = temp / output.name
        run(
            "git", "archive", "--format=tar.gz", f"--prefix={prefix}/",
            f"--output={candidate}", commit,
        )
        with tarfile.open(candidate, "r:gz") as archive:
            archive.extractall(temp / "inspect", filter="data")
        extracted = temp / "inspect" / prefix
        run(sys.executable, str(extracted / "scripts" / "release_audit.py"),
            "--root", str(extracted), cwd=extracted)
        os.replace(candidate, output)

    digest = sha256(output)
    checksum = output.with_suffix(output.suffix + ".sha256")
    checksum.write_text(f"{digest}  {output.name}\n", encoding="utf-8")
    print(f"release: {output}")
    print(f"sha256: {digest}")


if __name__ == "__main__":
    main()
