"""How the container is started. It is not run here."""

import json
from pathlib import Path

import numpy as np
import pytest

from boresight_hand import npu
from boresight_hand.backend import BackendError

PATHS = {"palm": Path("/m/palm-1.onnx"), "hand": Path("/m/hand-2.onnx")}


@pytest.fixture
def installed(tmp_path, monkeypatch):
    """An NPU and AMD's runtime, as far as `npu_models` looks."""
    (tmp_path / "ai/venv/bin").mkdir(parents=True)
    (tmp_path / "ai/venv/bin/activate").touch()
    monkeypatch.setattr(npu, "DEVICE", tmp_path)
    monkeypatch.setattr(npu, "cache_dir", lambda: tmp_path / "cache")
    return tmp_path / "ai"


class Worker:
    providers = {"palm": [npu.PROVIDER], "hand": [npu.PROVIDER]}

    def __init__(self, command, models, name):
        self.command, self.models, self.closed = command, models, False

    def close(self):
        self.closed = True


class Answers:
    """A model that answers everything with one number."""

    def __init__(self, value):
        self.value = value

    def run(self, model, blob):
        return [np.full((2, 2), self.value, np.float32)]


@pytest.fixture(autouse=True)
def no_models(monkeypatch):
    monkeypatch.setattr(npu, "LocalModels", lambda paths: Answers(1.0))
    monkeypatch.setattr(Worker, "run", Answers(1.02).run, raising=False)


@pytest.mark.parametrize("wrong", [0.0, 1.2, float("nan")])
def test_wrong_answers_are_refused(installed, monkeypatch, wrong):
    started = []

    class Wrong(Worker):
        run = Answers(wrong).run

        def __init__(self, *args):
            super().__init__(*args)
            started.append(self)

    monkeypatch.setattr(npu, "WorkerModels", Wrong)
    with pytest.raises(BackendError, match="palm model gives wrong answers"):
        npu.npu_models(installed, PATHS)
    assert started[0].closed


def test_the_container_gets_the_npu_and_no_network(installed, monkeypatch):
    monkeypatch.setattr(npu, "WorkerModels", Worker)
    worker = npu.npu_models(installed, PATHS)
    text = " ".join(worker.command)
    assert f"--device {npu.DEVICE}" in text
    assert "--network=none" in text
    assert f"{installed}:/ryzen-ai:ro" in text


def test_the_models_are_named_as_the_container_sees_them(installed, monkeypatch):
    monkeypatch.setattr(npu, "WorkerModels", Worker)
    worker = npu.npu_models(installed, PATHS)
    assert "/m:/models:ro" in worker.command
    assert worker.models["hand"]["path"] == "/models/hand-2.onnx"
    ((provider, options),) = worker.models["hand"]["providers"]
    assert provider == npu.PROVIDER
    assert all(isinstance(value, str) for value in options.values())
    config = installed.parent / "cache/npu" / Path(options["config_file"]).name
    assert json.loads(config.read_text()) == npu.VAIML


def test_a_model_left_on_the_cpu_is_an_error(installed, monkeypatch):
    class OnCpu(Worker):
        providers = {"palm": [npu.PROVIDER], "hand": ["CPUExecutionProvider"]}

    monkeypatch.setattr(npu, "WorkerModels", OnCpu)
    with pytest.raises(BackendError, match="hand"):
        npu.npu_models(installed, PATHS)


def test_what_is_missing_is_named(installed, monkeypatch, tmp_path):
    with pytest.raises(BackendError, match="install.sh"):
        npu.npu_models(tmp_path / "nowhere", PATHS)
    monkeypatch.setattr(npu, "DEVICE", tmp_path / "accel0")
    with pytest.raises(BackendError, match="no NPU"):
        npu.npu_models(installed, PATHS)
