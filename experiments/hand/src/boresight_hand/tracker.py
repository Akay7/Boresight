"""One hand's 21 landmarks, frame after frame.

Finding a hand and following it are different jobs. The palm detector sees
the whole picture at 192 px, where a hand at TV distance is a few pixels,
so the search also looks at overlapping square tiles, a few per frame.
Once found, the landmark model runs on a crop placed by the previous
frame's landmarks, and the search does not run again until the hand is
lost.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import cv2
import numpy as np

from boresight_hand.backend import Models

WRIST, INDEX_KNUCKLE, INDEX_TIP, MIDDLE_KNUCKLE = 0, 5, 8, 9
PALM_SIZE = 192
HAND_SIZE = 224
PALM_SCORE = 0.5
HAND_SCORE = 0.5
TILES_PER_FRAME = 4
# The next crop is placed by the palm and the lower finger joints only, as
# in MediaPipe: fingertips would resize and shift it with every bend.
STABLE = [0, 1, 2, 3, 5, 6, 9, 10, 13, 14, 17, 18]


@dataclass(frozen=True)
class Roi:
    """A square on the image, turned so the hand in it points up."""

    cx: float
    cy: float
    size: float
    angle: float

    def to_image(self, n: int = HAND_SIZE) -> np.ndarray:
        """The 2x3 matrix from crop pixels (n x n) to image pixels."""
        s = self.size / n
        c, d = math.cos(self.angle) * s, math.sin(self.angle) * s
        half = n / 2
        return np.array(
            [
                [c, -d, self.cx - half * (c - d)],
                [d, c, self.cy - half * (d + c)],
            ]
        )


def upright_angle(base: np.ndarray, knuckle: np.ndarray) -> float:
    dx, dy = knuckle - base
    return math.atan2(dx, -dy)


def _shifted(centre: np.ndarray, angle: float, up: float) -> tuple[float, float]:
    """`centre` moved `up` pixels toward the fingers."""
    return (
        float(centre[0] + math.sin(angle) * up),
        float(centre[1] - math.cos(angle) * up),
    )


def roi_from_palm(box: np.ndarray, points: np.ndarray) -> Roi:
    """From the detector's palm box and 7 palm points (0 the wrist, 2 the
    middle knuckle). Shift and scale are MediaPipe's."""
    angle = upright_angle(points[0], points[2])
    size = float(max(box[2] - box[0], box[3] - box[1]))
    cx, cy = _shifted((box[:2] + box[2:]) / 2, angle, 0.5 * size)
    return Roi(cx, cy, 2.6 * size, angle)


def roi_from_landmarks(points: np.ndarray) -> Roi:
    """Where the next frame's crop goes, from this frame's landmarks."""
    knuckles = (points[5] + points[13]) / 4 + points[MIDDLE_KNUCKLE] / 2
    angle = upright_angle(points[WRIST], knuckles)
    c, s = math.cos(angle), math.sin(angle)
    turn = np.array([[c, -s], [s, c]])  # upright to image
    upright = points[STABLE] @ turn
    low, high = upright.min(axis=0), upright.max(axis=0)
    width, height = high - low
    cx, cy = _shifted(turn @ ((low + high) / 2), angle, 0.1 * height)
    return Roi(cx, cy, 2.0 * float(max(width, height)), angle)


def anchors() -> np.ndarray:
    """The palm detector's 2016 anchor centres, in 0..1."""
    out = []
    for cells, per_cell in ((24, 2), (12, 6)):
        ys, xs = np.mgrid[0:cells, 0:cells]
        centres = (np.stack([xs.ravel(), ys.ravel()], axis=1) + 0.5) / cells
        out.append(np.repeat(centres, per_cell, axis=0))
    return np.concatenate(out).astype(np.float32)


def search_tiles(width: int, height: int) -> list[tuple[int, int, int]]:
    """Squares (x, y, side) to look for a palm in: the whole frame, then
    full-height ones, then half-height ones, each overlapping its
    neighbour by about a third or more."""
    tiles = [(0, 0, max(width, height))]
    for side in (min(width, height), min(width, height) // 2):
        xs, ys = (
            np.linspace(
                0, extent - side, math.ceil((extent - side) / (side * 2 / 3)) + 1
            )
            for extent in (width, height)
        )
        tiles += [(int(x), int(y), side) for y in ys for x in xs]
    return tiles


class HandTracker:
    def __init__(self, models: Models) -> None:
        """`models` runs "palm" and "hand"."""
        self._models = models
        self._anchors = anchors()
        self._roi: Roi | None = None
        self._next_tile = 0

    @property
    def tracking(self) -> bool:
        return self._roi is not None

    def process(self, frame: np.ndarray) -> np.ndarray | None:
        """The hand's 21 landmarks in `frame` (BGR), as (21, 2) image
        pixels, or None when there is no hand."""
        if self._roi is not None:
            points = self._landmarks(frame, self._roi)
            if points is not None:
                self._roi = roi_from_landmarks(points)
                return points
            self._roi = None
        # A false palm fails here, and must not end the search: the same one
        # would come first in every frame and hide the hand for good.
        for tile in self._tiles(frame):
            roi = self._detect_palm(frame, tile)
            if roi is None:
                continue
            points = self._landmarks(frame, roi)
            if points is not None:
                self._roi = roi_from_landmarks(points)
                return points
        return None

    def _tiles(self, frame: np.ndarray) -> list[tuple[int, int, int]]:
        """The whole frame, and the next few tiles in turn."""
        height, width = frame.shape[:2]
        whole, *tiles = search_tiles(width, height)
        start = self._next_tile
        self._next_tile = (start + TILES_PER_FRAME) % len(tiles)
        turn = [tiles[(start + i) % len(tiles)] for i in range(TILES_PER_FRAME)]
        return [whole, *turn]

    def _detect_palm(self, frame: np.ndarray, tile: tuple[int, int, int]) -> Roi | None:
        x, y, side = tile
        scale = side / PALM_SIZE
        crop = frame[y : y + side, x : x + side]
        size = (round(crop.shape[1] / scale), round(crop.shape[0] / scale))
        small = cv2.resize(crop, size, interpolation=cv2.INTER_AREA)
        blob = np.zeros((1, PALM_SIZE, PALM_SIZE, 3), np.float32)
        blob[0, : size[1], : size[0]] = small[..., ::-1] / 255.0
        deltas, scores = self._models.run("palm", blob)
        best = int(scores[0, :, 0].argmax())
        if scores[0, best, 0] < math.log(PALM_SCORE / (1 - PALM_SCORE)):
            return None
        origin = self._anchors[best] * PALM_SIZE
        row = deltas[0, best]
        centre, extent = row[:2] + origin, row[2:4]
        box = np.concatenate([centre - extent / 2, centre + extent / 2])
        points = row[4:18].reshape(7, 2) + origin
        offset = np.array([x, y], np.float32)
        return roi_from_palm(box * scale + np.tile(offset, 2), points * scale + offset)

    def _landmarks(self, frame: np.ndarray, roi: Roi) -> np.ndarray | None:
        matrix = roi.to_image()
        crop = cv2.warpAffine(
            frame,
            matrix,
            (HAND_SIZE, HAND_SIZE),
            flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
        )
        blob = (crop[..., ::-1] / 255.0).astype(np.float32)[None]
        landmarks, score, *_ = self._models.run("hand", blob)
        if score[0, 0] < HAND_SCORE:
            return None
        points = landmarks.reshape(21, 3)[:, :2]
        return points @ matrix[:, :2].T + matrix[:, 2]
