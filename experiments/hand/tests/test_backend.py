"""The worker's protocol, run on the CPU with a tiny model of its own."""

import sys

import numpy as np
import pytest
from onnx import TensorProto, helper, save

from boresight_hand.backend import WORKER, BackendError, LocalModels, WorkerModels


@pytest.fixture
def model(tmp_path):
    """Two outputs of different shapes: x + x, and x's shape kept as x * x."""

    def info(name, shape):
        return helper.make_tensor_value_info(name, TensorProto.FLOAT, shape)

    graph = helper.make_graph(
        [
            helper.make_node("Add", ["x", "x"], ["twice"]),
            helper.make_node("ReduceSum", ["x"], ["sum"], keepdims=1),
        ],
        "tiny",
        [info("x", [2, 3])],
        [info("twice", [2, 3]), info("sum", [1, 1])],
    )
    path = tmp_path / "tiny.onnx"
    opset = [helper.make_opsetid("", 17)]
    save(helper.make_model(graph, opset_imports=opset, ir_version=9), path)
    return path


def worker(path):
    models = {"tiny": {"path": str(path), "providers": ["CPUExecutionProvider"]}}
    return WorkerModels([sys.executable, str(WORKER)], models, "test")


def test_the_worker_answers_as_the_model_does_here(model):
    x = np.arange(6, dtype=np.float32).reshape(2, 3)
    here, there = LocalModels({"tiny": model}), worker(model)
    try:
        assert there.providers == {"tiny": ["CPUExecutionProvider"]}
        for blob in (x, x[:, ::-1]):  # a view must arrive as it reads
            for a, b in zip(
                here.run("tiny", blob), there.run("tiny", blob), strict=True
            ):
                np.testing.assert_array_equal(a, b)
    finally:
        there.close()


def test_a_bad_request_is_an_error_and_the_worker_goes_on(model):
    there = worker(model)
    try:
        with pytest.raises(BackendError):
            there.run("tiny", np.zeros((5, 5), np.float32))
        with pytest.raises(BackendError):
            there.run("unknown", np.zeros((2, 3), np.float32))
        assert there.run("tiny", np.ones((2, 3), np.float32))[1] == 6
    finally:
        there.close()


def test_a_model_that_does_not_load_says_why(tmp_path):
    with pytest.raises(BackendError, match="missing.onnx"):
        worker(tmp_path / "missing.onnx")


def test_a_command_that_does_not_exist():
    with pytest.raises(BackendError, match="no-such-program"):
        WorkerModels(["no-such-program"], {}, "test")


def test_a_worker_that_dies_is_an_error_not_a_hang(model):
    there = worker(model)
    there._process.kill()
    there._process.wait()
    with pytest.raises(BackendError):
        there.run("tiny", np.zeros((2, 3), np.float32))
    there.close()


def test_a_provider_that_is_not_there(model):
    with pytest.raises(BackendError, match="NoSuchProvider"):
        LocalModels({"tiny": model}, "NoSuchProvider")
