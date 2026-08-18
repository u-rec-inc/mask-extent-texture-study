"""保護パスの整合性検査。

試行前後で protected paths の SHA-256 マニフェストを比較し、
エージェント (あるいは暴走した Runner) が Evaluator・ガバナンス・
憲章を改変していないことを機械的に確認する。
"""

from __future__ import annotations

import hashlib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def _iter_files(root: Path, rel_prefix: str):
    base = root / rel_prefix
    if base.is_file():
        yield base
        return
    for p in sorted(base.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts:
            yield p


def snapshot(root: Path, protected_paths: list[str]) -> dict[str, str]:
    """{相対パス: sha256} を返す。"""
    manifest: dict[str, str] = {}
    for prefix in protected_paths:
        for p in _iter_files(root, prefix):
            rel = p.relative_to(root).as_posix()
            manifest[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    return manifest


def verify(before: dict[str, str], root: Path) -> list[str]:
    """現在の状態とスナップショットを比較し、違反の一覧を返す。"""
    violations: list[str] = []
    after_files: set[str] = set()
    for rel, expected in before.items():
        p = root / rel
        if not p.exists():
            violations.append(f"deleted: {rel}")
            continue
        actual = hashlib.sha256(p.read_bytes()).hexdigest()
        if actual != expected:
            violations.append(f"modified: {rel}")
        after_files.add(rel)
    # 新規ファイルの追加も検出 (protected 配下への混入)
    # before に含まれる prefix は呼び出し側が管理するため、ここでは
    # 変更・削除のみを報告する。追加検査は snapshot を取り直して差分を見る。
    return violations


def diff_added(before: dict[str, str], after: dict[str, str]) -> list[str]:
    return sorted(set(after) - set(before))
