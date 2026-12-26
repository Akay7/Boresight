"""The window, driven by hand: no camera, microphone or real cursor."""

import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication
from test_aim import TV, landmarks_for
from test_shooter import Cursor

from boresight_hand import app as application
from boresight_hand.aim import Phase, Session
from boresight_hand.shooter import Shooter
from boresight_hand.voice import BamListener

PREVIEW = np.zeros((270, 480, 3), np.uint8)


@pytest.fixture(scope="module", autouse=True)
def qt():
    yield QApplication.instance() or QApplication([])


class Player:
    """Points at whatever the window asks for."""

    def __init__(self, play=False, listener=None):
        self.cursor = Cursor()
        self.session = Session(tuple(TV * 1000), check=not play)
        self.window = application.Window(
            self.session, Shooter(self.cursor), "mm", "TEST", listener, play
        )
        self.window.resize(960, 540)
        self.window.show()
        self.t = 0.0

    def frames(self, seconds, target=None):
        for _ in range(round(seconds * 30)):
            self.t += 1 / 30
            at = target or self.session.target or (0.5, 0.5)
            self.window.on_tracked(self.t, landmarks_for(at), PREVIEW, 3.0, 30.0)

    def calibrate(self):
        while self.session.phase is not Phase.FREE:
            assert self.t < 60
            self.frames(0.1)


def test_playing_hides_the_window_and_moves_the_cursor():
    player = Player(play=True)
    player.calibrate()
    assert not player.window.isVisible()
    player.frames(2, target=(0.25, 0.6))
    assert player.cursor.did[-1] == pytest.approx((0.25, 0.6), abs=0.02)


def test_a_shout_clicks_at_the_aim(monkeypatch):
    player = Player(play=True)
    player.calibrate()
    player.frames(2, target=(0.25, 0.6))
    began = player.t
    player.frames(0.3, target=(0.7, 0.3))  # already on the way elsewhere
    monkeypatch.setattr(application.time, "monotonic", lambda: player.t)
    player.cursor.did.clear()
    player.window.on_fired(began)
    where, what = player.cursor.did
    assert what == "press"
    assert where == pytest.approx((0.25, 0.6), abs=0.02)
    player.frames(0.2)
    assert "release" in player.cursor.did


def test_the_test_window_measures_first_and_stays(capsys):
    player = Player()
    player.calibrate()
    assert player.window.isVisible()
    assert "fingertip: usually" in capsys.readouterr().out
    player.window.grab()  # paints the report and the aim


def test_shouts_are_learned_before_the_calibration_starts():
    listener = BamListener(lambda clip: np.ones(2) / np.sqrt(2))
    player = Player(listener=listener)
    player.frames(10)
    assert player.session.target == (0.5, 0.5)  # the first one, still
    assert "0 of 5" in player.window._lines()[-1]
    player.window.grab()
    listener._bam = np.ones(2)
    player.frames(4)
    assert player.session.target != (0.5, 0.5)
