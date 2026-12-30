"""Where the hand models run: in this process, or in a worker elsewhere."""

from __future__ import annotations

import json
import math
import subprocess
import threading
from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

import numpy as np

WORKER = Path(__file__).with_name("npu_worker.py")


class BackendError(RuntimeError):
    """The models cannot run there, and why."""


class Models(Protocol):
    # What to show the player, such as "CPU".
    name: str

    def run(self, model: str, blob: np.ndarray) -> list[np.ndarray]: ...

    def close(self) -> None: ...


class LocalModels:
    """ONNX Runtime in this process."""

    def __init__(
        self,
        paths: dict[str, Path],
        provider: str = "CPUExecutionProvider",
        threads: int = 4,
    ) -> None:
        import onnxruntime as ort

        available = ort.get_available_providers()
        if provider not in available:
            raise BackendError(f"no {provider} here, only {', '.join(available)}")
        options = ort.SessionOptions()
        options.intra_op_num_threads = threads
        self._sessions = {
            name: ort.InferenceSession(path, options, providers=[provider])
            for name, path in paths.items()
        }
        self.name = provider.removesuffix("ExecutionProvider")

    def run(self, model: str, blob: np.ndarray) -> list[np.ndarray]:
        session = self._sessions[model]
        return session.run(None, {session.get_inputs()[0].name: blob})

    def close(self) -> None:
        self._sessions.clear()


class WorkerModels:
    """`npu_worker.py`, started by `command`, on the other end of a pipe."""

    def __init__(self, command: Sequence[str], models: dict, name: str) -> None:
        self.name = name
        self._lock = threading.Lock()
        try:
            self._process = subprocess.Popen(
                [*command, json.dumps(models)],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
            )
        except OSError as error:
            raise BackendError(f"could not start {command[0]}: {error}") from error
        try:
            self.providers: dict[str, list[str]] = self._receive()["ready"]
        except BackendError:
            self.close()
            raise

    def _receive(self) -> dict:
        line = self._process.stdout.readline()
        if not line:
            raise BackendError(f"the {self.name} worker stopped; see its output above")
        message = json.loads(line)
        if "error" in message:
            raise BackendError(f"{self.name}: {message['error']}")
        return message

    def run(self, model: str, blob: np.ndarray) -> list[np.ndarray]:
        blob = np.ascontiguousarray(blob, np.float32)
        header = json.dumps({"model": model, "shape": blob.shape}).encode()
        with self._lock:
            try:
                self._process.stdin.write(header + b"\n" + blob.tobytes())
                self._process.stdin.flush()
            except OSError as error:
                raise BackendError(f"the {self.name} worker stopped") from error
            out = []
            for shape in self._receive()["shapes"]:
                data = self._process.stdout.read(4 * math.prod(shape))
                out.append(np.frombuffer(data, np.float32).reshape(shape))
            return out

    def close(self) -> None:
        """Ends the worker: it stops by itself when its input closes."""
        try:
            self._process.stdin.close()
        except OSError:
            pass  # it is gone already
        try:
            self._process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self._process.kill()
            self._process.wait()
        self._process.stdout.close()
