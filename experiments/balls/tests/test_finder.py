from functools import cache
from pathlib import Path
from time import perf_counter

import numpy as np
import pytest
from scene import THREE, Webcam, aimed, photograph, player, room

from boresight_balls.finder import Finder, Learner, Spot, best_set, hue_gap
from boresight_balls.gun import COLOURS, parse_gun, read_gun

GUN = read_gun(Path(__file__).parents[1] / "gun.toml")
WEBCAM = Webcam()
ROOM = cache(lambda light: room(light=light))

# How the room is lit, and whether the balls are. The webcam's short exposure
# makes a room dark when the balls are bright.
LIT = {"lit": True, "light": 0.35}
UNLIT = {"lit": False, "light": 1.0}


def seen(muzzle=(100, 100, 1950), target=(0.5, 0.5), names=GUN.names, **options):
    """A picture of the gun, and where its balls are in it."""
    background = options.pop("background", None)
    light = options.get("light", 0.35)
    if background is None:
        background = ROOM(light)
    picture = background.copy()
    player(picture, 900 + muzzle[0] * 0.6, light)
    centres, radii = WEBCAM.sees(aimed(THREE, target, muzzle, roll=4))
    shown = [i for i, name in enumerate(names) if name is not None]
    frame = photograph(
        picture,
        centres[shown],
        radii[shown],
        [names[i] for i in shown],
        **options,
    )
    return frame, centres, radii


def learn(gun=GUN, frames=20, **options):
    light = options.get("light", 0.35)
    background = options.get("background", ROOM(light))
    empty = background.copy()
    player(empty, 850, light)  # the player is there, the gun is not
    learner = Learner(gun)
    for i in range(5):
        learner.add_room(photograph(empty, seed=i))
    for i in range(frames):
        learner.look(seen((100 + 3 * i, 100, 1950), seed=i, **options)[0])
        if learner.colours:
            break
    return learner


@pytest.fixture(scope="module")
def lit():
    return learn(**LIT)


@pytest.fixture(scope="module")
def unlit():
    return learn(**UNLIT)


def finder(learner, gun=GUN):
    return Finder(gun, learner.colours, learner.room())


@pytest.mark.parametrize("which", ["lit", "unlit"])
def test_each_ball_is_learned_and_named(which, request):
    learner = request.getfixturevalue(which)
    assert learner.problem == ""
    assert [c.name for c in learner.colours] == list(GUN.names)
    for colour in learner.colours:
        assert hue_gap(colour.hue, COLOURS[colour.name]) < 15
        assert colour.lit is (which == "lit")


def test_things_of_the_same_colour_in_the_room_are_not_learned_or_followed():
    lamps = [
        ((400, 400), 14, (60, 220, 50)),
        ((1200, 300), 14, (235, 90, 30)),
        ((600, 500), 14, (200, 40, 230)),
    ]
    background = room(extra=lamps) * 0.35
    learner = learn(background=background, **LIT)
    assert learner.colours
    find = finder(learner)
    frame, centres, _ = seen(background=background, **LIT)
    spots = find.follow(frame)
    for name, centre in zip(GUN.names, centres, strict=True):
        assert (spots[name].x, spots[name].y) == pytest.approx(centre, abs=1)
    # Without the gun, the lamps do not take its place.
    empty = photograph(background, seed=3)
    for _ in range(3):
        assert find.follow(empty) == {}


def test_balls_that_look_alike_are_named_and_refused():
    gun = parse_gun(
        {
            "balls": ["green", "blue", "purple"],
            "muzzle": "green",
            "ball_mm": 40,
            "distances": {"green-blue": 236, "green-purple": 236, "blue-purple": 140},
        }
    )
    nearly_blue = (235, 60, 50)
    learner = learn(gun, names=("green", "blue", nearly_blue), **LIT)
    assert learner.colours is None
    assert "the blue and the purple ball" in learner.problem


def test_a_missing_ball_is_named_until_it_comes_back(lit):
    learner = learn(names=("green", None, "magenta"), **LIT)
    assert learner.colours is None
    assert learner.problem == "Cannot find the blue ball."
    for i in range(Learner.NEEDED):
        learner.look(seen(seed=i, **LIT)[0])
    assert learner.colours


def errors(find, frames=30, moving=0.0, **options):
    """How far off the centres are as the gun moves, and how many are lost."""
    off, lost, took = [], 0, []
    for i in range(frames):
        place = (100 + 6 * moving * np.sin(i / 4) + 0.4 * i, 100 + 0.6 * i, 1950)
        frame, centres, _ = seen(
            place, (0.3 + i / 80, 0.5), seed=100 + i, moving=moving, **options
        )
        start = perf_counter()
        spots = find.follow(frame)
        took.append(perf_counter() - start)
        lost += len(centres) - len(spots)
        if len(spots) == len(centres):
            off.append([(spots[n].x, spots[n].y) for n in GUN.names] - centres)
    return np.array(off), lost, took


@pytest.mark.parametrize("moving", [0, 5])
def test_lit_balls_are_followed_to_a_fraction_of_a_pixel(lit, moving):
    off, lost, _ = errors(finder(lit), moving=moving, **LIT)
    assert lost == 0
    assert np.sqrt((off**2).mean()) < 0.25
    assert np.percentile(np.abs(off), 95) < 0.4


@pytest.mark.parametrize("moving", [0, 5])
def test_unlit_balls_are_followed_with_one_shift_for_all(unlit, moving):
    """The lamp above makes all of them look a little higher. That moves the
    gun by a millimetre, not its direction, so what counts is how the balls
    lie to each other."""
    off, lost, _ = errors(finder(unlit), moving=moving, **UNLIT)
    assert lost == 0
    shift = off.mean(axis=(0, 1))
    assert np.hypot(*shift) < 1.2
    assert np.sqrt(((off - shift) ** 2).mean()) < 0.4


def test_a_picture_takes_little_time(lit):
    find = finder(lit)
    _, _, took = errors(find, frames=15, **LIT)
    assert np.median(took) < 0.015
    # Also when a ball is hidden and the whole picture is searched for it.
    _, _, took = errors(find, frames=15, names=("green", None, "magenta"), **LIT)
    assert np.median(took) < 0.015


def test_a_hidden_ball_is_not_made_up_and_is_found_again_elsewhere(lit):
    find = finder(lit)
    assert set(find.follow(seen(**LIT)[0])) == set(GUN.names)
    hidden = {"names": ("green", None, "magenta")} | LIT
    for i in range(5):
        assert set(find.follow(seen(seed=i, **hidden)[0])) == {"green", "magenta"}
    frame, centres, _ = seen((-300, 0, 1800), **LIT)  # it moved meanwhile
    spots = find.follow(frame)
    for name, centre in zip(GUN.names, centres, strict=True):
        assert (spots[name].x, spots[name].y) == pytest.approx(centre, abs=1)


def test_a_ball_half_behind_a_finger_keeps_its_centre(lit):
    find = finder(lit)
    find.follow(seen(**LIT)[0])
    frame, centres, radii = seen(seed=1, **LIT)
    x, y = centres[0]
    r = radii[0]
    left = round(x + 0.4 * r)
    frame[round(y - 2 * r) : round(y + 2 * r), left : left + 30] = (38, 49, 66)
    spot = find.follow(frame)["green"]
    assert (spot.x, spot.y) == pytest.approx((x, y), abs=1)


def test_spots_that_no_gun_could_show_do_not_go_together():
    ball = Spot(500, 500, 14, 1.0)
    near = Spot(520, 530, 13, 0.9)
    far = Spot(1500, 500, 14, 1.0)  # rounder, but a metre away
    big = Spot(560, 520, 40, 1.0)
    found = {"green": [ball], "blue": [far, near], "magenta": [big]}
    assert best_set(GUN, found) == {"green": ball, "blue": near}
