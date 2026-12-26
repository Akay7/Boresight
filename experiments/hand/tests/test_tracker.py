import math
from itertools import pairwise

import numpy as np
import pytest

from boresight_hand.tracker import (
    PALM_SIZE,
    HandTracker,
    Roi,
    anchors,
    roi_from_landmarks,
    search_tiles,
)


def test_the_crop_turns_a_sideways_hand_upright():
    # Fingers point right on the image, so crop "up" is image "right".
    matrix = Roi(500, 300, 224, math.pi / 2).to_image()
    assert matrix @ [112, 112, 1] == pytest.approx([500, 300])
    assert matrix @ [112, 12, 1] == pytest.approx([600, 300])


def test_fingertips_do_not_move_the_crop():
    rng = np.random.default_rng(0)
    points = rng.uniform(100, 300, (21, 2))
    bent = points.copy()
    bent[[8, 12, 16, 20]] += 50
    assert roi_from_landmarks(points) == roi_from_landmarks(bent)


def test_anchors():
    assert anchors().shape == (2016, 2)
    assert anchors()[0] == pytest.approx([0.5 / 24, 0.5 / 24])


@pytest.mark.parametrize("size", [(1920, 1080), (1280, 720), (640, 480), (480, 480)])
def test_tiles_overlap_and_reach_every_edge(size):
    width, height = size
    for side in (min(size), min(size) // 2):
        tiles = [t for t in search_tiles(*size)[1:] if t[2] == side]
        for axis, extent in ((0, width), (1, height)):
            starts = sorted({t[axis] for t in tiles})
            assert starts[0] == 0 and starts[-1] + side == extent
            assert all(b - a <= side * 0.7 for a, b in pairwise(starts))


class FakeModels:
    """A hand at a fixed place: the detector sees it only in tiles that are
    small enough, and `gone` hides it."""

    name = "fake"

    def __init__(self, false_palm=False):
        self.calls, self.gone, self.false_palm = [], False, false_palm

    def run(self, model, blob):
        self.calls.append(model)
        if model == "hand":
            seen = not self.gone and blob.max() > 0.9
            points = np.zeros((21, 3), np.float32) + 112
            points[:, 1] = np.linspace(180, 60, 21)
            points[9] = (112, 120, 0)
            return [points.reshape(1, 63), np.array([[float(seen)]]), None, None]
        assert model == "palm"
        deltas = np.zeros((1, 2016, 18), np.float32)
        scores = np.full((1, 2016, 1), -9.0, np.float32)
        bright = np.argwhere(blob[0, ..., 0] > 0.9)
        whole_frame = self.calls.count("palm") % 5 == 1
        if self.false_palm and whole_frame:
            best = 0  # top left, where there is nothing
        elif len(bright) >= 30:
            y, x = bright.mean(axis=0) / PALM_SIZE
            best = int(np.abs(anchors() - [x, y]).sum(axis=1).argmin())
        else:
            return [deltas, scores]
        scores[0, best] = 9
        deltas[0, best, 2:4] = 20
        deltas[0, best, 4:18] = [0, 10, 0, 0, 0, -10, *[0] * 8]
        return [deltas, scores]

    def close(self): ...


def frame_with_hand():
    frame = np.zeros((1080, 1920, 3), np.uint8)
    frame[700:720, 1500:1520] = 255
    return frame


@pytest.mark.parametrize("false_palm", [False, True])
def test_a_small_hand_is_found_in_the_tiles(false_palm):
    models = FakeModels(false_palm)
    tracker, frame = HandTracker(models), frame_with_hand()
    found = [tracker.process(frame) is not None for _ in range(8)]
    assert any(found)


def test_a_found_hand_is_followed_without_searching():
    models = FakeModels()
    tracker, frame = HandTracker(models), frame_with_hand()
    while tracker.process(frame) is None:
        assert len(models.calls) < 100
    assert tracker.tracking
    models.calls.clear()
    tracker._roi = Roi(1510, 710, 200, 0.0)
    assert tracker.process(frame) is not None
    assert models.calls == ["hand"]


def test_a_lost_hand_starts_the_search_again():
    models = FakeModels()
    tracker = HandTracker(models)
    tracker._roi = Roi(1510, 710, 200, 0.0)
    models.gone = True
    assert tracker.process(frame_with_hand()) is None
    assert not tracker.tracking
    assert "palm" in models.calls
