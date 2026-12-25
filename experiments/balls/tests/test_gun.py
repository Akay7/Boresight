from itertools import combinations
from pathlib import Path

import numpy as np
import pytest

from boresight_balls.gun import GunError, parse_gun, read_gun

EXAMPLE = Path(__file__).parents[1] / "gun.toml"


def described(points, muzzle="green", **changes):
    """The description of a gun with balls at these places."""
    names = ["green", "blue", "magenta", "yellow"][: len(points)]
    distances = {
        f"{names[i]}-{names[j]}": float(np.linalg.norm(np.subtract(p, q)))
        for (i, p), (j, q) in combinations(enumerate(points), 2)
    }
    return {
        "balls": names,
        "muzzle": muzzle,
        "ball_mm": 40,
        "distances": distances,
    } | changes


THREE = [(0, 0, 0), (-70, -50, 220), (70, -50, 220)]
FOUR = [*THREE, (0, 70, 140)]


def test_the_example_can_be_used():
    gun = read_gun(EXAMPLE)
    assert gun.names[0] == "green"
    assert gun.distance("magenta", "blue") == 140


@pytest.mark.parametrize("points", [THREE, FOUR])
def test_the_shape_has_the_distances_with_the_muzzle_in_front(points):
    gun = parse_gun(described(points))
    assert len(gun.shapes) == len(points) - 2
    for shape in gun.shapes:
        assert shape[0] == pytest.approx([0, 0, 0])
        assert shape[1:, 2].min() > 100
        for (i, p), (j, q) in combinations(enumerate(points), 2):
            made = np.linalg.norm(shape[i] - shape[j])
            assert made == pytest.approx(np.linalg.norm(np.subtract(p, q)), abs=1e-6)


def test_one_of_the_two_shapes_of_four_balls_is_the_gun_and_not_its_mirror_image():
    def handed(p):
        return np.sign(np.linalg.det(np.asarray(p[1:], float) - p[0]))

    shapes = parse_gun(described(FOUR)).shapes
    assert sorted(handed(shape) for shape in shapes) == [-1, 1]


def test_the_muzzle_ball_comes_first_wherever_it_is_listed():
    gun = parse_gun(described([THREE[1], THREE[0], THREE[2]], muzzle="blue"))
    assert gun.names == ("blue", "green", "magenta")


@pytest.mark.parametrize(
    "description, message",
    [
        (described(THREE[:2]), "at least three"),
        (described(THREE) | {"balls": ["green", "blue", "teal"]}, "no colour 'teal'"),
        (described(THREE) | {"balls": ["green", "blue", "blue"]}, "two balls are blue"),
        (described(THREE, muzzle="red"), "at the muzzle"),
        (described([(0, 0, 0), (0, 5, 110), (0, 0, 220)]), "out to the side"),
        (described([(0, 0, 0), (-50, 0, 30), (50, 0, 30)]), "move them back"),
        (described(THREE, ball_mm="40"), "ball_mm"),
        (described(THREE, distances={"green-blue": 236}), "measure green-magenta and"),
        (
            described(
                THREE,
                distances={"green-blue": 100, "green-magenta": 300, "blue-magenta": 90},
            ),
            "green-magenta is longer than",
        ),
        (
            described(
                THREE,
                distances={"green-blue": 30, "green-magenta": 236, "blue-magenta": 236},
            ),
            "between the centres",
        ),
        (described(THREE, distances={"green-red": 100}), "'green-red' is not two"),
    ],
)
def test_a_gun_that_cannot_aim_is_refused_with_the_reason(description, message):
    with pytest.raises(GunError, match=message):
        parse_gun(description)


def test_four_distances_that_fit_no_gun_are_named():
    description = described(FOUR)
    # Every three of them make a triangle, but the four do not fit together.
    description["distances"] |= {"blue-magenta": 280, "green-yellow": 80}
    with pytest.raises(GunError, match="no gun has these.*Measure .*green-yellow"):
        parse_gun(description)


def test_a_file_that_is_not_there_or_not_toml_is_named(tmp_path):
    with pytest.raises(GunError, match="cannot read"):
        read_gun(tmp_path / "none.toml")
    (tmp_path / "bad.toml").write_text("balls = [")
    with pytest.raises(GunError, match="bad.toml"):
        read_gun(tmp_path / "bad.toml")
