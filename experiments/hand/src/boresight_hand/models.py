"""The models, downloaded once at a pinned revision and checked.

- palm, hand: MediaPipe's palm detector and hand landmarker, converted to
  ONNX by OpenCV Zoo. Apache-2.0, about 4 MB each.
- mel, speech: Google's speech embedding (Apache-2.0) and the spectrogram it
  takes, converted to ONNX by openWakeWord. About 1 MB each.
"""

from __future__ import annotations

import hashlib
import os
import urllib.request
from pathlib import Path

MODELS = {
    "palm": (
        "https://huggingface.co/opencv/palm_detection_mediapipe/resolve/"
        "233e619dcea1759bf6de707b9b904fe30881ea55/palm_detection_mediapipe_2023feb.onnx",
        "78ff51c38496b7fc8b8ebdb6cc8c1abb02fa6c38427c6848254cdaba57fcce7c",
    ),
    "hand": (
        "https://huggingface.co/opencv/handpose_estimation_mediapipe/resolve/"
        "4b2a0b446e5cf2f11fb6b2c7251091c035d2c1f7/handpose_estimation_mediapipe_2023feb.onnx",
        "db0898ae717b76b075d9bf563af315b29562e11f8df5027a1ef07b02bef6d81c",
    ),
    "mel": (
        "https://github.com/dscripka/openWakeWord/releases/download/v0.5.1/"
        "melspectrogram.onnx",
        "ba2b0e0f8b7b875369a2c89cb13360ff53bac436f2895cced9f479fa65eb176f",
    ),
    "speech": (
        "https://github.com/dscripka/openWakeWord/releases/download/v0.5.1/"
        "embedding_model.onnx",
        "70d164290c1d095d1d4ee149bc5e00543250a7316b59f31d056cff7bd3075c1f",
    ),
}


def cache_dir() -> Path:
    base = os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
    return Path(base) / "boresight-hand"


def model_path(name: str) -> Path:
    """Where the model is, after downloading it if it is not there yet."""
    url, sha256 = MODELS[name]
    path = cache_dir() / f"{name}-{sha256[:12]}.onnx"
    if path.exists():
        return path
    print(f"downloading the {name} model")
    with urllib.request.urlopen(url, timeout=60) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != sha256:
        raise RuntimeError(f"the {name} model is not the expected file: {url}")
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".part")
    partial.write_bytes(data)
    partial.replace(path)
    return path
