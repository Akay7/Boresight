from time import perf_counter

import numpy as np
import pytest
from boresight_hand.aim import CALIBRATION_TARGETS, CHECK_TARGETS
from scene import FOUR, THREE, TV, Webcam, turned
from shooter import ASIDE, HOME, PICTURE, SCREEN_MM, Shooter
from test_gun import described

from boresight_balls.calibration import (
    CalibrationError,
    Shot,
    TooClose,
    calibrate,
    distance_notes,
)
from boresight_balls.gun import parse_gun
from boresight_balls.pose import solve


def measured(layout, off=0.0, seed=0):
    """The gun's file, written with a ruler that is `off` mm out."""
    rng = np.random.default_rng(seed)
    description = described(layout)
    for key in description["distances"]:
        description["distances"][key] += float(rng.choice([-off, off]))
    return parse_gun(description)


def shoot(player, place, targets=CALIBRATION_TARGETS):
    return [Shot(t, player.see(player.hold(t, place), 15)) for t in targets]


def misses(rig, player, place):
    out = []
    for target in CHECK_TARGETS:
        # The aim is judged by where the gun points, not where it should.
        sight, player.sight = player.sight, 0.0
        seen = player.see(player.hold(target, place), 15)
        player.sight = sight
        aim = rig.aim(solve(rig.shape, seen, rig.optics))
        out.append(np.linalg.norm((np.array(aim) - target) * TV))
    return out


def calibrated(layout, seed, off=0.0, **player):
    gun = measured(layout, off, seed)
    player = Shooter(layout, seed, **player)
    places = shoot(player, HOME), shoot(player, HOME + ASIDE)
    return gun, player, calibrate(gun, places, SCREEN_MM, PICTURE)


@pytest.mark.parametrize("layout", [THREE, FOUR], ids=["three", "four"])
def test_a_careful_player_gets_a_careful_aim(layout):
    still, aside = [], []
    for seed in range(3):
        _, player, rig = calibrated(layout, seed, sight=0.0)
        still += misses(rig, player, HOME)
        aside += misses(rig, player, HOME + [300, 0, 0])
    assert np.median(still) < 4
    assert np.median(aside) < 5


@pytest.mark.parametrize("focal", [0.85, 1.15])
def test_wrong_measurements_are_corrected(focal):
    """The ruler 3 mm off, the focal length 15% and the ball size 8%, and a
    player who sights 10 mm off."""
    still, aside = [], []
    for seed in range(14):  # one player's luck varies between 3 and 20 mm
        _, player, rig = calibrated(THREE, seed, 3.0, focal=focal, looks=1.08)
        still.append(np.median(misses(rig, player, HOME)))
        aside.append(np.median(misses(rig, player, HOME + [300, 0, 0])))
    assert np.median(still) < 10
    assert np.median(aside) < 15


def test_the_laptop_may_stand_beside_the_tv():
    """On a table to one side, nearer to the player, and turned to them."""
    webcam = Webcam(at=np.array([850.0, 350.0, 500.0]), axes=turned(-25, 5, 3))
    still, aside = [], []
    for seed in range(4):
        _, player, rig = calibrated(THREE, seed, 3.0, webcam=webcam)
        still += misses(rig, player, HOME)
        aside += misses(rig, player, HOME + [300, 0, 0])
    assert np.median(still) < 12
    assert np.median(aside) < 15


def test_the_fit_does_not_keep_the_player_waiting():
    start = perf_counter()
    calibrated(FOUR, 0)
    assert perf_counter() - start < 3


def test_a_second_place_too_close_is_refused():
    player = Shooter(THREE)
    places = shoot(player, HOME), shoot(player, HOME + [100, 0, 50])
    with pytest.raises(TooClose):
        calibrate(measured(THREE), places, SCREEN_MM, PICTURE)


def test_shots_that_do_not_agree_are_refused():
    player = Shooter(THREE)
    first, second = shoot(player, HOME), shoot(player, HOME + ASIDE)
    # Two shots at each other's targets.
    first[1], first[3] = (
        Shot(first[1].target, first[3].seen),
        Shot(first[3].target, first[1].seen),
    )
    with pytest.raises(CalibrationError, match="do not agree"):
        calibrate(measured(THREE), (first, second), SCREEN_MM, PICTURE)


def test_a_distance_far_from_the_measured_one_is_named_with_both():
    player = Shooter(THREE)
    description = described(THREE)
    description["distances"]["blue-magenta"] = 170  # 140 on the gun
    gun = parse_gun(description)
    places = shoot(player, HOME), shoot(player, HOME + ASIDE)
    notes = distance_notes(gun, calibrate(gun, places, SCREEN_MM, PICTURE))
    assert any(n.startswith("blue-magenta is 170 mm in the gun's file") for n in notes)


def test_right_distances_are_not_mentioned():
    for seed in range(3):
        gun, _, rig = calibrated(THREE, seed, 3.0)
        assert distance_notes(gun, rig) == ()


def test_a_barrel_past_the_screen_aims_past_it():
    _, player, rig = calibrated(THREE, 0, sight=0.0)
    seen = player.see(player.hold((1.2, 0.5), HOME), 15)
    x, y = rig.aim(solve(rig.shape, seen, rig.optics))
    assert x == pytest.approx(1.2, abs=0.05)
    assert y == pytest.approx(0.5, abs=0.05)
