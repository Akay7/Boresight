from time import perf_counter

import numpy as np
import pytest
from scene import FOUR, THREE, Webcam, aimed, turned
from test_gun import described

from boresight_balls.finder import Spot
from boresight_balls.gun import parse_gun
from boresight_balls.pose import Optics, Seen, Tracker, solve

GUNS = {3: parse_gun(described(THREE)), 4: parse_gun(described(FOUR))}
LAYOUTS = {3: THREE, 4: FOUR}
WEBCAM = Webcam()


def spots_of(centres, radii, names):
    return {
        name: Spot(*centre, radius, 1.0)
        for name, centre, radius in zip(names, centres, radii, strict=True)
    }


def held(yaw, pitch, roll, at, n=3, rng=None, noise=0.0):
    """A gun turned away from the webcam's axis, and its spots."""
    turn = turned(yaw, pitch, roll)
    balls = LAYOUTS[n] @ turn.T + at
    webcam = Webcam(at=np.zeros(3), axes=np.eye(3))
    centres, radii = webcam.sees(balls)
    if rng is not None:
        centres = centres + rng.normal(0, noise, centres.shape)
        radii = radii * (1 + rng.normal(0, 0.02, len(radii)))
    return turn, spots_of(centres, radii, GUNS[n].names)


def places(gun, pose, n):
    """Where the pose puts the balls: the shape's own axes do not matter."""
    return min(
        (shape @ pose.turn.T + pose.at for shape in gun.shapes),
        key=lambda p: np.linalg.norm(p - n),
    )


def test_poses_up_to_40_degrees_off_the_axis_are_found_from_nothing():
    rng = np.random.default_rng(0)
    gun = GUNS[3]
    optics = Optics.usual(gun, (1920, 1080))
    for _ in range(150):
        yaw, pitch, roll = rng.uniform(-1, 1, 3) * 40
        at = np.array(
            [rng.uniform(-400, 400), rng.uniform(-250, 250), rng.uniform(1600, 2600)]
        )
        turn, spots = held(yaw, pitch, roll, at, rng=rng, noise=0.2)
        pose = solve(gun.shapes[0], Seen.of(gun, spots), optics)
        assert pose is not None
        # The direction from the middle of the back balls to the muzzle.
        truly = turn @ THREE[1:].mean(axis=0)
        found = pose.turn @ gun.shapes[0][1:].mean(axis=0)
        cosine = truly @ found / np.linalg.norm(truly) / np.linalg.norm(found)
        assert np.degrees(np.arccos(min(1, cosine))) < 5
        assert pose.at == pytest.approx(at, abs=60)


def test_a_spot_that_is_not_the_ball_is_passed_over():
    gun = GUNS[3]
    tracker = Tracker(gun, (1920, 1080))
    _, spots = held(5, -5, 10, [0, 0, 2000])
    truth = spots["green"]
    # Rounder than the ball and close enough for a gun, but the wrong size
    # for where it would have to be.
    fake = Spot(truth.x + 150, truth.y - 60, truth.r * 0.75, 1.0)
    found = {name: [spot] for name, spot in spots.items()}
    found["green"] = [fake, Spot(truth.x, truth.y, truth.r, 0.9)]
    picked, sure = tracker.pick(found)
    assert sure and picked["green"].x == truth.x
    # With only the wrong one there is no pose.
    tracker = Tracker(gun, (1920, 1080))
    found["green"] = [Spot(truth.x + 150, truth.y - 150, truth.r * 0.7, 1.0)]
    _, sure = tracker.pick(found)
    assert not sure and tracker.pose is None


@pytest.mark.parametrize("hidden", ["green", "blue", "magenta", "yellow"])
def test_four_balls_do_with_three(hidden):
    gun = GUNS[4]
    tracker = Tracker(gun, (1920, 1080))
    turn, spots = held(10, 5, 5, np.array([100.0, 50, 1900]), n=4)
    found = {name: [spot] for name, spot in spots.items()}
    for _ in range(20):
        tracker.pick(found)
    del found[hidden]
    picked, sure = tracker.pick(found)
    assert sure and len(picked) == 3
    truth = FOUR @ turn.T + [100, 50, 1900]
    assert places(gun, tracker.pose, truth) == pytest.approx(truth, abs=5)


def test_three_balls_do_not_do_with_two():
    gun = GUNS[3]
    tracker = Tracker(gun, (1920, 1080))
    _, spots = held(0, 0, 0, [0, 0, 2000])
    found = {name: [spot] for name, spot in spots.items()}
    assert tracker.pick(found)[1]
    del found["blue"]
    picked, sure = tracker.pick(found)
    assert set(picked) == {"green", "magenta"}
    assert not sure and tracker.pose is None


def test_a_gun_pointed_away_from_the_webcam_has_no_pose():
    gun = GUNS[3]
    seen = Seen.of(gun, held(180, 0, 0, [0, 0, 2000])[1])
    pose = solve(gun.shapes[0], seen, Optics.usual(gun, (1920, 1080)))
    # Its balls look the other way round, which another turn may explain, but
    # never one that points away.
    assert pose is None or pose.turn[2, 2] > 0


def test_a_pose_takes_little_time():
    gun = GUNS[4]
    tracker = Tracker(gun, (1920, 1080))
    centres, radii = WEBCAM.sees(aimed(FOUR, (0.4, 0.4), (100, 100, 1950)))
    found = {n: [s] for n, s in spots_of(centres, radii, gun.names).items()}
    for _ in range(20):
        tracker.pick(found)
    took = []
    for _ in range(20):
        start = perf_counter()
        tracker.pick(found)
        took.append(perf_counter() - start)
    assert np.median(took) < 0.005
