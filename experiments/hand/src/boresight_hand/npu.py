"""The hand models on an AMD NPU, in a container.

`npu/install.sh` makes the image and the directory this uses. The first run
compiles each model for the NPU, which takes minutes; the result is kept in
the cache directory, and later runs load it.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from boresight_hand.backend import (
    WORKER,
    BackendError,
    LocalModels,
    Models,
    WorkerModels,
)
from boresight_hand.models import cache_dir

IMAGE = "localhost/boresight-hand-npu:1.9.0"
DEVICE = Path("/dev/accel/accel0")
PROVIDER = "VitisAIExecutionProvider"

INPUTS = {"palm": (1, 192, 192, 3), "hand": (1, 224, 224, 3)}
# Of an output's largest value. BF16 rounds: the palm model was 2% off.
TOLERANCE = 0.05

# AMD's own settings for a float model, which it runs in BF16.
VAIML = {
    "passes": [
        {"name": "init", "plugin": "vaip-pass_init"},
        {
            "name": "vaiml_partition",
            "plugin": "vaip-pass_vaiml_partition",
            "vaiml_config": {
                "optimize_level": 1,
                "preferred_data_storage": "auto",
            },
        },
    ],
    "target": "VAIML",
    "targets": [{"name": "VAIML", "pass": ["init", "vaiml_partition"]}],
}


def command(runtime: Path, cache: Path, models: Path) -> list[str]:
    """Starts the worker in the container, all but its last argument. The
    paths inside are the ones `worker_models` names."""
    return [
        "podman", "run", "--rm", "-i", "--network=none",
        # SELinux keeps containers from the NPU otherwise.
        "--security-opt", "label=disable",
        "--device", str(DEVICE), "--group-add", "keep-groups",
        "-v", f"{runtime}:/ryzen-ai:ro",
        "-v", f"{models}:/models:ro",
        "-v", f"{cache}:/cache",
        "-v", f"{WORKER}:/npu_worker.py:ro",
        IMAGE,
        # The runtime's environment, then the worker with its argument as is.
        "bash", "-c",
        'source /ryzen-ai/venv/bin/activate >&2 && exec python /npu_worker.py "$1"',
        "worker",
    ]  # fmt: skip


def worker_models(paths: dict[str, Path]) -> dict:
    return {
        name: {
            "path": f"/models/{path.name}",
            "providers": [
                [
                    PROVIDER,
                    {
                        "config_file": "/cache/vaiml.json",
                        "cache_dir": "/cache",
                        # The file's name has its checksum in it.
                        "cache_key": path.stem,
                        "enable_cache_file_io_in_mem": "0",
                    },
                ]
            ],
        }
        for name, path in paths.items()
    }


def npu_models(runtime: Path, paths: dict[str, Path]) -> WorkerModels:
    runtime = runtime.resolve()
    if not DEVICE.exists():
        raise BackendError(f"there is no NPU here: no {DEVICE}")
    if not (runtime / "venv/bin/activate").exists():
        raise BackendError(f"no Ryzen AI in {runtime}: see npu/install.sh")
    (model_dir,) = {path.parent for path in paths.values()}
    cache = cache_dir() / "npu"
    cache.mkdir(parents=True, exist_ok=True)
    (cache / "vaiml.json").write_text(json.dumps(VAIML))
    worker = WorkerModels(
        command(runtime, cache, model_dir), worker_models(paths), "NPU"
    )
    try:
        for name, providers in worker.providers.items():
            if PROVIDER not in providers:
                raise BackendError(
                    f"the {name} model did not go to the NPU: {providers}"
                )
        check(worker, LocalModels(paths))
    except BackendError:
        worker.close()
        raise
    return worker


def check(npu: Models, cpu: Models) -> None:
    """BackendError unless the NPU answers as the CPU does.

    It may not, and not say so: on a Strix Halo, with Ryzen AI 1.9.0, the
    hand model timed out once and from then on returned zeros.
    """
    rng = np.random.default_rng(0)
    for name, shape in INPUTS.items():
        blob = rng.random(shape, np.float32)
        for want, got in zip(cpu.run(name, blob), npu.run(name, blob), strict=True):
            largest = float(np.abs(want).max())
            if not np.abs(got - want).max() <= TOLERANCE * largest:  # nor NaN
                raise BackendError(f"the {name} model gives wrong answers on the NPU")
