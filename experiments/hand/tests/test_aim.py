"""The aim, against a simulated player in front of a TV."""

import numpy as np
import pytest

from boresight_hand.aim import Calibration, Dwell, Phase, Session

TV = np.array([1.21, 0.68])  # 55 inches, metres
EYE = np.array([0.1, -0.05, 2.5])  # from the screen's centre, y down
SHOULDER = EYE + [0.2, 0.25, 0.0]
CAMERA = np.array([0.0, 0.45, 0.1])  # a laptop below the TV
FOCAL_PX = 1370  # 1920 px wide, 70 degrees


def landmarks_for(target, eye=EYE, rng=None):
    """Where the camera sees a hand whose fingertip covers `target`, on an
    arm of fixed length."""
    aimed = np.array([*((np.array(target) - 0.5) * TV), 0.0])
    ray = (aimed - eye) / np.linalg.norm(aimed - eye)
    to_eye = eye - SHOULDER
    b = ray @ to_eye
    tip = eye + ray * (-b + np.sqrt(b * b - to_eye @ to_eye + 0.7**2))
    along = (tip - SHOULDER) / 0.7
    hand = np.array([tip - along * 0.19 * (1 - i / 20) for i in range(21)])
    hand += np.linspace(0.04, 0, 21)[:, None] * [0.0, 1.0, 0.0]
    hand[[8, 20]] = hand[[20, 8]]
    seen = hand - CAMERA
    points = seen[:, :2] / seen[:, 2:] * FOCAL_PX * [-1, 1] + [960, 540]
    return points if rng is None else points + rng.normal(0, 0.3, points.shape)


def play(session, eye=EYE, seconds=60):
    rng = np.random.default_rng(0)
    for t in np.arange(0, seconds, 1 / 30):
        if session.phase is Phase.FREE:
            return
        session.update(float(t), landmarks_for(session.target, eye, rng))


def test_calibrates_checks_and_aims():
    session = Session(tuple(TV * 1000))
    play(session)
    assert session.phase is Phase.FREE
    tip = session.report[0]
    assert tip.name == "fingertip"
    assert tip.worst < 25  # mm, on a TV 1210 mm wide
    session.update(100.0, landmarks_for((0.25, 0.6)))
    assert session.aim == pytest.approx((0.25, 0.6), abs=0.02)


def test_no_hand_no_aim():
    session = Session((1, 1))
    play(session)
    session.update(100.0, None)
    assert session.aim is None


def test_a_hand_that_never_moves_takes_one_target_only():
    dwell, still = Dwell(), landmarks_for((0.5, 0.5))
    taken = [dwell.update(t, still) is not None for t in np.arange(0, 10, 1 / 30)]
    assert sum(taken) == 1


def test_a_moving_hand_is_not_a_dwell():
    dwell = Dwell()
    for t in np.arange(0, 5, 1 / 30):
        moving = landmarks_for((0.5 + 0.4 * np.sin(4 * t), 0.5))
        assert dwell.update(t, moving) is None


def test_corners_in_a_line_are_refused():
    line = [np.full((5, 3, 2), 100.0 * i) for i in range(5)]
    with pytest.raises(ValueError):
        Calibration(line)
