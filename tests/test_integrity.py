"""保護パス整合性検査のテスト。"""

from __future__ import annotations

from pathlib import Path

from governance import integrity


def test_snapshot_and_clean_verify(tmp_path):
    (tmp_path / "evaluator").mkdir()
    (tmp_path / "evaluator" / "a.py").write_text("x = 1")
    snap = integrity.snapshot(tmp_path, ["evaluator/"])
    assert snap and integrity.verify(snap, tmp_path) == []


def test_detect_modification_and_deletion(tmp_path):
    (tmp_path / "evaluator").mkdir()
    f = tmp_path / "evaluator" / "a.py"
    f.write_text("x = 1")
    snap = integrity.snapshot(tmp_path, ["evaluator/"])
    f.write_text("x = 2  # tampered")
    assert integrity.verify(snap, tmp_path) == ["modified: evaluator/a.py"]
    f.unlink()
    assert integrity.verify(snap, tmp_path) == ["deleted: evaluator/a.py"]


def test_diff_added(tmp_path):
    before = {"a": "h1"}
    after = {"a": "h1", "b": "h2"}
    assert integrity.diff_added(before, after) == ["b"]
