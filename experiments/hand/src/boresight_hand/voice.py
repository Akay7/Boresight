"""BAM: a shout as the trigger.

The player shouts BAM a few times and that is all the training there is, so
it works for any voice and any word. Every sudden sound is then cut out,
turned into a vector by a small pretrained speech model (Google's speech
embedding, through openWakeWord), and compared with those shouts.

It answers a fixed time after the sound begins, not when it ends, and says
when that was: by the answer, the hand may be on its way to the next
target.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from importlib.resources import files

import numpy as np

from boresight_hand.backend import Models

RATE = 16_000
HOP = 160  # 10 ms
WINDOW = 400  # 25 ms
MEL_FRAMES = 76  # what the embedding model takes: 760 ms
CLIP = (MEL_FRAMES + 3) * HOP  # samples that make exactly that many frames
LISTEN_S = 0.3  # how much of a sound is heard before deciding
BEFORE_S = 0.15  # and how much of what came just before it


def _filterbank(bands: int = 24) -> np.ndarray:
    edges = np.linspace(*2595 * np.log10(1 + np.array([80, 7600]) / 700), bands + 2)
    edges = 700 * (10 ** (edges / 2595) - 1)
    bins = np.fft.rfftfreq(512, 1 / RATE)
    left, centre, right = edges[:-2, None], edges[1:-1, None], edges[2:, None]
    rising = (bins - left) / (centre - left)
    falling = (right - bins) / (right - centre)
    # Not scaled to equal areas: the wider, higher bands then count for more,
    # which puts the onset on the consonant. Measured, that hears 5% more.
    return np.maximum(0, np.minimum(rising, falling))


_BANK = _filterbank()
_HANN = np.hanning(WINDOW)


def level_db(window: np.ndarray) -> float:
    """How loud 25 ms are, in the bands speech uses."""
    power = np.abs(np.fft.rfft(window * _HANN, 512)) ** 2
    return float(10 * np.log10(np.mean(_BANK @ power + 1e-6)))


@dataclass(frozen=True)
class Sound:
    """A sudden sound, heard for LISTEN_S."""

    onset: float  # when it began, on the clock the samples were stamped with
    clip: np.ndarray  # the CLIP samples up to LISTEN_S after the onset
    level: float  # its loudest moment, dB


class OnsetDetector:
    """Cuts sudden sounds out of a stream.

    A sound begins when the level jumps well above the room's own noise.
    That is followed slowly upward, so a long noise becomes normal only
    after a while, and quickly downward.
    """

    JUMP_DB = 15.0
    FLOOR_UP_DB = 0.05  # a frame: 5 dB a second
    FLOOR_DOWN = 0.2
    # After a sound, the level must drop and rise by this much for another
    # one, or its own echo would be the next.
    DIP_DB = 8.0
    # A microphone may open with digital silence, which is not the room.
    WARM_UP = 50  # frames

    def __init__(self) -> None:
        self._samples = np.zeros(CLIP)
        self._pending = 0  # samples at the end not looked at yet
        self._floor = 0.0
        self._warm_up = self.WARM_UP
        self._left = 0  # frames still to hear of the current sound
        self._onset = 0.0
        self._peak = 0.0
        self._armed = True
        self._valley = math.inf

    def feed(self, samples: np.ndarray, t_end: float) -> list[Sound]:
        """`samples` (-1..1, mono, RATE), the last of them heard at `t_end`."""
        out = []
        for start in range(0, len(samples), HOP):
            block = samples[start : start + HOP]
            self._samples = np.concatenate([self._samples[-CLIP:], block])
            self._pending += len(block)
            if self._pending < HOP:
                continue
            self._pending -= HOP
            end = len(self._samples) - self._pending
            t = t_end - (len(samples) - start - len(block) + self._pending) / RATE
            if self._step(level_db(self._samples[end - WINDOW : end]), t):
                # Silence before that: the last BAM must not be in this one.
                clip = np.zeros(CLIP)
                heard = round((LISTEN_S + BEFORE_S) * RATE)
                clip[-heard:] = self._samples[end - heard : end]
                out.append(Sound(self._onset, clip, self._peak))
        return out

    def _step(self, level: float, t: float) -> bool:
        """One frame. Whether a sound has been heard for long enough."""
        if self._warm_up:
            self._warm_up -= 1
            self._floor = level
            return False
        if level < self._floor:
            self._floor += self.FLOOR_DOWN * (level - self._floor)
        else:
            self._floor += min(self.FLOOR_UP_DB, level - self._floor)

        if self._left:
            self._peak = max(self._peak, level)
            self._left -= 1
            if self._left == 0:
                self._valley = math.inf
            return self._left == 0
        if not self._armed:
            self._peak = max(self._peak, level)
            faded = level < self._peak - self.DIP_DB
            self._armed = faded or level < self._floor + self.JUMP_DB
        self._valley = min(self._valley, level)
        rose = self._valley == math.inf or level > self._valley + self.DIP_DB
        if self._armed and rose and level > self._floor + self.JUMP_DB:
            self._onset, self._peak = t, level
            self._left = round(LISTEN_S * RATE / HOP)
            self._armed = False
        return False


class SpeechEmbedding:
    """A clip as a direction in which the same word, said by anyone, points
    the same way. `voice_space.npz` is what turns the model's own output into
    that; `tools/fit_voice.py` made it."""

    def __init__(self, models: Models) -> None:
        """`models` runs "mel" and "speech"."""
        self._models = models
        with np.load(str(files("boresight_hand") / "voice_space.npz")) as space:
            self._mean, self._turn = space["mean"], space["turn"]

    def raw(self, clip: np.ndarray) -> np.ndarray:
        # At one loudness, in the 16-bit range the model was made for.
        loud = clip * (0.3 / max(1e-4, float(np.abs(clip).max()))) * 32767
        (mel,) = self._models.run("mel", loud.astype(np.float32)[None])
        mel = mel.reshape(-1, 32)[-MEL_FRAMES:] / 10 + 2
        blob = mel[None, :, :, None].astype(np.float32)
        return self._models.run("speech", blob)[0].ravel()

    def __call__(self, clip: np.ndarray) -> np.ndarray:
        return unit((self.raw(clip) - self._mean) @ self._turn)


def unit(vector: np.ndarray) -> np.ndarray:
    return vector / max(1e-9, float(np.linalg.norm(vector)))


class BamListener:
    """Learns the player's BAM, then reports each one."""

    SHOUTS = 5
    # Cosine with the player's average shout. On words of 0.3 s and more by
    # many speakers, 0.4 heard 79% and took 5% of other words for it.
    ALIKE = 0.4
    # The same between one shout and the few others, which is a rougher
    # average: lower, or it would refuse players it can hear.
    LEARN_ALIKE = 0.15
    # While learning, sounds this close together are one shout: the loudest
    # is taken, not the breath or the click before it.
    ONE_SHOUT_S = 0.5
    # A shout counts from this far below the quietest one learned, so that
    # talk at normal loudness does not shoot.
    QUIETER_DB = 10.0

    def __init__(self, embed: Callable[[np.ndarray], np.ndarray]) -> None:
        self._embed = embed
        self._onsets = OnsetDetector()
        self.restart()

    def restart(self) -> None:
        """Forget the player's shouts and learn them again."""
        self.problem: str | None = None
        self._shouts: list[Sound] = []
        self._vectors: list[np.ndarray] = []
        self._bam: np.ndarray | None = None
        self._least_db = 0.0

    @property
    def ready(self) -> bool:
        return self._bam is not None

    @property
    def learned(self) -> int:
        """How many shouts it has so far."""
        return len(self._shouts)

    def feed(self, samples: np.ndarray, t_end: float) -> list[float]:
        """When each BAM that has now been recognised began."""
        out = []
        for sound in self._onsets.feed(samples, t_end):
            vector = self._embed(sound.clip)
            if not self.ready:
                self._learn(sound, vector)
            elif sound.level >= self._least_db and vector @ self._bam >= self.ALIKE:
                out.append(sound.onset)
        return out

    def _learn(self, sound: Sound, vector: np.ndarray) -> None:
        if self._shouts and sound.onset - self._shouts[-1].onset < self.ONE_SHOUT_S:
            if sound.level <= self._shouts[-1].level:
                return
            self._shouts.pop()
            self._vectors.pop()
        self._shouts.append(sound)
        self._vectors.append(vector)
        if len(self._shouts) < self.SHOUTS:
            return
        # A cough among the shouts is left out; if most differ, start over.
        total = sum(self._vectors)
        alike = [
            (shout.level, v)
            for shout, v in zip(self._shouts, self._vectors, strict=True)
            if unit(total - v) @ v >= self.LEARN_ALIKE
        ]
        if len(alike) <= self.SHOUTS // 2:
            self.restart()
            self.problem = "Those did not sound alike. Shout it the same way each time."
            return
        self.problem = None
        self._least_db = min(level for level, _ in alike) - self.QUIETER_DB
        self._bam = unit(sum(v for _, v in alike))
