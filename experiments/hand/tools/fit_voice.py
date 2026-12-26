"""Makes src/boresight_hand/voice_space.npz.

    uv run python tools/fit_voice.py speech_commands_v0.02/

From Google's Speech Commands v0.02 (CC BY 4.0), unpacked: how much one word
varies between speakers in the embedding model's output, so that comparing
two sounds can discount it. The words are ordinary ones, none like BAM.
"""

import os
import sys
import wave
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from boresight_hand.backend import LocalModels
from boresight_hand.models import model_path
from boresight_hand.voice import RATE, OnsetDetector, SpeechEmbedding

WORDS = (
    "backward eight five left marvin nine no off"
    " one seven sheila six three tree two wow"
).split()
CLIPS = 400  # of each word
RIDGE = 0.3

embedding = None


def start() -> None:
    global embedding
    paths = {name: model_path(name) for name in ("mel", "speech")}
    embedding = SpeechEmbedding.__new__(SpeechEmbedding)  # there is no space yet
    embedding._models = LocalModels(paths, threads=1)


def embed(path: Path) -> np.ndarray | None:
    with wave.open(str(path)) as clip:
        data = clip.readframes(clip.getnframes())
    samples = np.frombuffer(data, "<i2") / 32768
    hiss = max(1e-4, np.percentile(np.abs(samples), 10))
    rng = np.random.default_rng(0)
    samples = np.concatenate(
        [rng.normal(0, hiss, RATE), samples, rng.normal(0, hiss, RATE // 2)]
    )
    sounds = OnsetDetector().feed(samples, len(samples) / RATE)
    if not sounds:
        return None
    return embedding.raw(max(sounds, key=lambda s: s.level).clip)


def main() -> None:
    root = Path(sys.argv[1])
    paths = [p for w in WORDS for p in sorted((root / w).glob("*.wav"))[:CLIPS]]
    with ProcessPoolExecutor(min(12, os.cpu_count()), initializer=start) as pool:
        found = list(pool.map(embed, paths, chunksize=32))
    word = np.array(
        [p.parent.name for p, v in zip(paths, found, strict=True) if v is not None]
    )
    vectors = np.array([v for v in found if v is not None])
    spread = np.zeros((vectors.shape[1],) * 2)
    for w in WORDS:
        around = vectors[word == w] - vectors[word == w].mean(axis=0)
        spread += around.T @ around / len(vectors)
    spread += RIDGE * np.trace(spread) / len(spread) * np.eye(len(spread))
    turn = np.linalg.cholesky(np.linalg.inv(spread))
    out = Path(__file__).parents[1] / "src/boresight_hand/voice_space.npz"
    np.savez_compressed(
        out, mean=vectors.mean(axis=0).astype(np.float32), turn=turn.astype(np.float32)
    )
    print(
        f"{out}: {len(vectors)} clips of {len(WORDS)} words, {out.stat().st_size} bytes"
    )


if __name__ == "__main__":
    main()
