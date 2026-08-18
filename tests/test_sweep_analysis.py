import json

import numpy as np
import pytest
from PIL import Image

from sweep import analyze


def test_measure_coverage_uses_local_masks(tmp_path, monkeypatch):
    data = tmp_path / "datasets" / "example" / "data"
    data.mkdir(parents=True)
    Image.fromarray(np.array([[255, 0], [0, 0]], dtype=np.uint8)).save(data / "mask.png")
    (data / "annotations_dev.json").write_text(
        json.dumps(
            {
                "images": [
                    {
                        "background_only": False,
                        "mask": "mask.png",
                        "person_box": [0, 0, 2, 2],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(analyze, "REPO", tmp_path)

    assert analyze.measure_coverage("example") == 0.25


def test_measure_coverage_requires_local_dataset(tmp_path, monkeypatch):
    monkeypatch.setattr(analyze, "REPO", tmp_path)

    with pytest.raises(FileNotFoundError, match="local dataset is not built"):
        analyze.measure_coverage("example")
