"""From hand landmarks to a point on the screen, and how good that is.

A player who points sights along the finger: eye, fingertip and target are
on one line. While the head stays put, the fingertip's place in the camera
picture therefore follows the target closely enough for one homography,
fitted from pointing at five known targets. No depth is needed. When the
head moves the fit no longer holds, and the player calibrates again.

Nothing here knows about Qt or the camera, so tests drive it with a
simulated player.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from enum import Enum

import cv2
import numpy as np
from boresight.one_euro import OneEuroFilter

from boresight_hand.tracker import INDEX_KNUCKLE, INDEX_TIP, WRIST

Point = tuple[float, float]

# Which part of the hand aims. All are calibrated at once, so they can be
# compared on the same movement.
AIM_POINTS = {
    "fingertip": [INDEX_TIP],
    "knuckle": [INDEX_KNUCKLE],
    "palm": [WRIST, 5, 9, 13, 17],
}

# Fractions of the screen. The check uses other places than the fit, so it
# measures the aim rather than the fit.
CALIBRATION_TARGETS: list[Point] = [
    (0.5, 0.5), (0.1, 0.1), (0.9, 0.1), (0.9, 0.9), (0.1, 0.9),
]  # fmt: skip
CHECK_TARGETS: list[Point] = [
    (0.5, 0.15), (0.85, 0.5), (0.5, 0.85), (0.15, 0.5),
    (0.3, 0.3), (0.7, 0.7), (0.7, 0.3), (0.3, 0.7),
]  # fmt: skip


def aim_points(landmarks: np.ndarray) -> np.ndarray:
    """One image position per entry of AIM_POINTS."""
    return np.array([landmarks[ids].mean(axis=0) for ids in AIM_POINTS.values()])


class Dwell:
    """Takes a target's samples once the hand has moved to it and is still.

    Distances are in hand lengths, so they mean the same at any range.
    """

    SETTLE_S = 1.5  # time to see a new target and point at it
    HOLD_S = 0.8
    STILL = 0.12
    MOVED = 0.1

    def __init__(self) -> None:
        self._window: deque[tuple[float, np.ndarray]] = deque()
        self._shown_at: float | None = None
        self._last: np.ndarray | None = None

    def update(self, t: float, landmarks: np.ndarray | None) -> np.ndarray | None:
        """The samples, (frames, aim points, 2), when the target is done."""
        if self._shown_at is None:
            self._shown_at = t
        if landmarks is None:
            self._window.clear()
            return None
        if t - self._shown_at < self.SETTLE_S:
            return None
        self._window.append((t, aim_points(landmarks)))
        while t - self._window[1 if len(self._window) > 1 else 0][0] >= self.HOLD_S:
            self._window.popleft()
        if t - self._window[0][0] < self.HOLD_S:
            return None
        samples = np.array([points for _, points in self._window])
        hand = float(np.ptp(landmarks, axis=0).max())
        tips = samples[:, 0]
        if np.ptp(tips, axis=0).max() > self.STILL * hand:
            return None
        here = np.median(tips, axis=0)
        if self._last is not None:
            if np.linalg.norm(here - self._last) < self.MOVED * hand:
                return None
        self._last = here
        self._window.clear()
        self._shown_at = None
        return samples


class Calibration:
    """One homography per aim point, camera picture to screen."""

    def __init__(self, samples: list[np.ndarray]) -> None:
        """`samples` as `Dwell` gave them, one per calibration target.
        ValueError if the hand did not move enough to fit anything."""
        image = np.array([np.median(s, axis=0) for s in samples])
        screen = np.array(CALIBRATION_TARGETS)
        self._maps = []
        for i in range(len(AIM_POINTS)):
            corners = image[1:5, i].astype(np.float32)
            area = cv2.contourArea(corners)
            matrix, _ = cv2.findHomography(image[:, i], screen)
            if matrix is None or area < 100 or not cv2.isContourConvex(corners):
                raise ValueError("the four corners do not form a usable shape")
            self._maps.append(matrix)

    def apply(self, points: np.ndarray) -> np.ndarray:
        """`points` (..., aim points, 2) as fractions of the screen."""
        out = np.empty_like(points, dtype=float)
        for i, matrix in enumerate(self._maps):
            flat = points[..., i, :].reshape(-1, 1, 2).astype(float)
            mapped = cv2.perspectiveTransform(flat, matrix)
            out[..., i, :] = mapped.reshape(points[..., i, :].shape)
        return out


@dataclass(frozen=True)
class Accuracy:
    """For one aim point, over the check targets, in the screen's units."""

    name: str
    typical: float  # median distance from the target
    worst: float
    jitter: float  # median spread (RMS) while holding still, unsmoothed


def accuracy(
    calibration: Calibration, samples: list[np.ndarray], screen: Point
) -> list[Accuracy]:
    size = np.array(screen)
    out = []
    mapped = [calibration.apply(s) * size for s in samples]
    for i, name in enumerate(AIM_POINTS):
        misses, spreads = [], []
        for target, points in zip(CHECK_TARGETS, mapped, strict=True):
            centre = np.median(points[:, i], axis=0)
            misses.append(float(np.linalg.norm(centre - np.array(target) * size)))
            spreads.append(float(np.sqrt(points[:, i].var(axis=0).sum())))
        out.append(
            Accuracy(
                name, float(np.median(misses)), max(misses), float(np.median(spreads))
            )
        )
    return out


class Phase(Enum):
    CALIBRATE = "calibrate"
    CHECK = "check"
    FREE = "free"


class Session:
    """Calibrate, check blind, then aim freely.

    The aim is not shown during the check: a player who sees it corrects
    it, and the numbers would describe the player.
    """

    def __init__(self, screen: Point, check: bool = True) -> None:
        """`screen` is its size, in the unit the report should use. Without
        `check`, aiming starts right after the calibration."""
        self._screen = screen
        self._check = check
        self.aim_with = 0
        self.restart()

    def restart(self) -> None:
        self.phase = Phase.CALIBRATE
        self.aim: Point | None = None
        self.report: list[Accuracy] = []
        self.problem: str | None = None
        self._samples: list[np.ndarray] = []
        self._dwell = Dwell()
        self._calibration: Calibration | None = None
        self._filter = OneEuroFilter()

    def use(self, index: int) -> None:
        self.aim_with = index
        self._filter = OneEuroFilter()

    @property
    def target(self) -> Point | None:
        if self.phase is Phase.CALIBRATE:
            return CALIBRATION_TARGETS[len(self._samples)]
        if self.phase is Phase.CHECK:
            return CHECK_TARGETS[len(self._samples)]
        return None

    def update(self, t: float, landmarks: np.ndarray | None) -> None:
        if self.phase is Phase.FREE:
            self.aim = None
            if landmarks is not None:
                x, y = self._calibration.apply(aim_points(landmarks))[self.aim_with]
                self.aim = self._filter.apply((float(x), float(y)), t=t)
            return
        samples = self._dwell.update(t, landmarks)
        if samples is None:
            return
        self._samples.append(samples)
        if self.phase is Phase.CALIBRATE:
            if len(self._samples) == len(CALIBRATION_TARGETS):
                try:
                    self._calibration = Calibration(self._samples)
                except ValueError as error:
                    self.restart()
                    self.problem = f"Calibration failed: {error}. Starting again."
                    return
                self.problem = None
                self.phase = Phase.CHECK if self._check else Phase.FREE
                self._samples = []
        elif len(self._samples) == len(CHECK_TARGETS):
            self.report = accuracy(self._calibration, self._samples, self._screen)
            self.phase, self._samples = Phase.FREE, []
