from __future__ import annotations

import sys

import numpy as np
import pytest

from evaluator.adapters.yolo import YoloAdapter
from governance.external_provider import load_external_factory


def _write_provider_module(tmp_path):
    module = tmp_path / "test_external_provider.py"
    module.write_text(
        """
class DetectorProvider:
    def detect(self, images):
        return [[{'box': [1, 2, 3, 4], 'score': 0.75, 'label': 1}] for _ in images]

def create_detector(**kwargs):
    assert kwargs['model_id'] == 'yolo26n'
    return DetectorProvider()

class DenseProvider:
    def dense_person_scores(self, batch):
        return batch.mean(dim=(1, 2, 3), keepdim=False).unsqueeze(1).repeat(1, 3)

def create_surrogate(**kwargs):
    assert kwargs['model_id'] == 'yolov8n'
    return DenseProvider()
""",
        encoding="utf-8",
    )
    return module


def test_detector_uses_explicit_external_factory(monkeypatch, tmp_path):
    _write_provider_module(tmp_path)
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setenv(
        "MASK_EXTENT_YOLO_DETECTOR_FACTORY",
        "test_external_provider:create_detector",
    )
    weight = tmp_path / "model.pt"
    weight.write_bytes(b"local test fixture")

    adapter = YoloAdapter(str(weight))
    adapter.load()
    result = adapter.detect([np.zeros((8, 8, 3), dtype=np.uint8)])

    assert result[0][0].box == (1.0, 2.0, 3.0, 4.0)
    assert result[0][0].score == 0.75
    assert result[0][0].label == 1


def test_surrogate_uses_provider_neutral_score_contract(monkeypatch, tmp_path):
    torch = pytest.importorskip("torch")
    from experiments.generator.optimized import (
        _external_dense_person_loss,
        _load_external_dense_surrogate,
    )

    _write_provider_module(tmp_path)
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setenv(
        "MASK_EXTENT_YOLO_SURROGATE_FACTORY",
        "test_external_provider:create_surrogate",
    )
    weight = tmp_path / "surrogate.pt"
    weight.write_bytes(b"local test fixture")
    sys.modules.pop("test_external_provider", None)

    provider = _load_external_dense_surrogate(str(weight), "cpu")
    batch = torch.full((2, 3, 8, 8), 0.75, requires_grad=True)
    loss = _external_dense_person_loss(provider, batch, topk=2, logit_space=True)
    loss.backward()

    assert torch.isfinite(loss)
    assert batch.grad is not None


def test_external_factory_rejects_provider_bundled_in_repository(monkeypatch):
    monkeypatch.setenv(
        "MASK_EXTENT_TEST_PROVIDER",
        "evaluator.adapters.yolo:YoloAdapter",
    )

    with pytest.raises(RuntimeError, match="outside this repository"):
        load_external_factory("MASK_EXTENT_TEST_PROVIDER")


def test_heuristic_planner_defaults_to_bundled_fasterrcnn(monkeypatch):
    from agent.planner import HeuristicPlanner, PlannerContext

    monkeypatch.delenv("MASK_EXTENT_YOLO_SURROGATE_FACTORY", raising=False)
    plan = HeuristicPlanner().propose(
        PlannerContext([], 30.0, next_hypothesis_seq=2, last_run_id=None)
    )

    assert plan["experiment"]["generator_params"]["surrogate"] == "fasterrcnn"


def test_heuristic_planner_allows_explicit_external_provider(monkeypatch):
    from agent.planner import HeuristicPlanner, PlannerContext

    monkeypatch.setenv(
        "MASK_EXTENT_YOLO_SURROGATE_FACTORY",
        "external_package:create_surrogate",
    )
    plan = HeuristicPlanner().propose(
        PlannerContext([], 30.0, next_hypothesis_seq=2, last_run_id=None)
    )

    assert plan["experiment"]["generator_params"]["surrogate"] == "ensemble"
