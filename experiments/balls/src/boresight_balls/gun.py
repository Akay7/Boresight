"""What the player says about the gun: which balls, and how far apart."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path

import numpy as np

# Names a player can use, and the hue each one starts from, in degrees. The
# webcam's own idea of the colour is learned later.
COLOURS = {
    "red": 0.0,
    "orange": 25.0,
    "yellow": 55.0,
    "green": 120.0,
    "cyan": 185.0,
    "blue": 225.0,
    "purple": 270.0,
    "magenta": 315.0,
}

# A ruler is a few millimetres out, so distances may disagree by this much.
SLACK_MM = 8.0
# How far to the side of a line, and how far behind the muzzle, there must be
# a ball. Less than this and the aim shakes too much to be of use.
MIN_ASIDE_MM = 30.0
MIN_BEHIND_MM = 80.0

Pair = frozenset[str]


class GunError(ValueError):
    """The description cannot be used. The message says what to change."""


@dataclass(frozen=True)
class Gun:
    ball_mm: float  # diameter
    names: tuple[str, ...]  # colours, the muzzle ball first
    distances: dict[Pair, float]  # between centres, mm

    def distance(self, a: str, b: str) -> float:
        return self.distances[frozenset((a, b))]

    @property
    def shapes(self) -> list[np.ndarray]:
        """Where the balls are in the gun, mm, in the order of `names`.

        The muzzle ball is at 0 and z points back from it, to the middle of
        the others. How the gun is turned about z is not known here. Four
        balls have a mirror image with the same distances, so they give two
        shapes.
        """
        points = _place(self._table())
        back = points[1:].mean(axis=0) - points[0]
        z = back / np.linalg.norm(back)
        # x is towards the ball that is furthest aside.
        aside = (points - points[0]) - np.outer((points - points[0]) @ z, z)
        x = aside[np.argmax(np.linalg.norm(aside, axis=1))]
        x = x / np.linalg.norm(x)
        axes = np.stack([x, np.cross(z, x), z], axis=1)
        shape = (points - points[0]) @ axes
        if len(self.names) == 3:
            return [shape]
        return [shape, shape * [1, -1, 1]]

    def _table(self) -> np.ndarray:
        return np.array(
            [
                [0.0 if a == b else self.distance(a, b) for b in self.names]
                for a in self.names
            ]
        )


def _place(table: np.ndarray) -> np.ndarray:
    """Points in space with these distances, or as near as there are."""
    n = len(table)
    centre = np.eye(n) - 1 / n
    values, vectors = np.linalg.eigh(-0.5 * centre @ table**2 @ centre)
    best = np.argsort(values)[::-1][:3]
    return vectors[:, best] * np.sqrt(np.maximum(values[best], 0))


def listed(names) -> str:
    names = list(names)
    return " and ".join([", ".join(names[:-1]), names[-1]] if names[1:] else names)


def read_gun(path: Path) -> Gun:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise GunError(f"cannot read {path}: {error}") from error
    try:
        return parse_gun(tomllib.loads(text))
    except (tomllib.TOMLDecodeError, GunError) as error:
        raise GunError(f"{path}: {error}") from error


def parse_gun(data: dict) -> Gun:
    names = data.get("balls")
    if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
        raise GunError('list the balls\' colours, as balls = ["green", "blue", "red"]')
    for name in names:
        if name not in COLOURS:
            raise GunError(f"no colour {name!r}, only {', '.join(COLOURS)}")
        if names.count(name) > 1:
            raise GunError(f"two balls are {name}: each needs a colour of its own")
    if len(names) < 3:
        raise GunError(f"{len(names)} balls are not enough: at least three are needed")
    if len(names) > 4:
        raise GunError(f"{len(names)} balls are too many: use three or four")

    muzzle = data.get("muzzle")
    if muzzle not in names:
        raise GunError(f"say which ball is at the muzzle: one of {', '.join(names)}")
    names = [muzzle, *(name for name in names if name != muzzle)]

    ball_mm = _length(data.get("ball_mm"), "ball_mm, the diameter of a ball,")
    gun = Gun(ball_mm, tuple(names), _distances(data.get("distances"), names, ball_mm))
    _check(gun)
    return gun


def _length(value: object, what: str) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise GunError(f"{what} has to be a number of millimetres")
    if not 0 < value < 2000:
        raise GunError(f"{what} is {value} mm, which cannot be right")
    return float(value)


def _distances(data: object, names: list[str], ball_mm: float) -> dict[Pair, float]:
    if not isinstance(data, dict):
        raise GunError("give the distance between every two balls, under [distances]")
    distances: dict[Pair, float] = {}
    for key, value in data.items():
        pair = frozenset(key.split("-"))
        if len(pair) != 2 or not pair <= set(names):
            raise GunError(
                f"{key!r} is not two of the balls, such as {'-'.join(names[:2])}"
            )
        if pair in distances:
            raise GunError(f"the distance {key} is there twice")
        distances[pair] = _length(value, f"the distance {key}")
        if distances[pair] < ball_mm:
            raise GunError(
                f"the distance {key} is less than a ball: measure between the centres"
            )
    missing = [
        f"{a}-{b}"
        for a, b in combinations(names, 2)
        if frozenset((a, b)) not in distances
    ]
    if missing:
        raise GunError(f"measure {listed(missing)} too")
    return distances


def _check(gun: Gun) -> None:
    names = gun.names
    for three in combinations(names, 3):
        pairs = sorted(combinations(three, 2), key=lambda pair: gun.distance(*pair))
        short, middle, long = (gun.distance(*pair) for pair in pairs)
        if long > short + middle + SLACK_MM:
            raise GunError(
                f"no gun has these distances: {'-'.join(pairs[2])} is longer than"
                f" {'-'.join(pairs[0])} and {'-'.join(pairs[1])} together."
                " Measure all three again"
            )

    table = gun._table()
    points = _place(table)
    made = np.linalg.norm(points[:, None] - points[None], axis=2)
    wrong = [
        f"{names[i]}-{names[j]}"
        for i, j in combinations(range(len(names)), 2)
        if abs(made[i, j] - table[i, j]) > SLACK_MM
    ]
    if wrong:
        raise GunError(f"no gun has these distances. Measure {listed(wrong)} again")

    line = np.linalg.svd(points - points.mean(axis=0))[2][0]
    along = np.outer((points - points.mean(axis=0)) @ line, line)
    aside = np.linalg.norm(points - points.mean(axis=0) - along, axis=1)
    if aside.max() < MIN_ASIDE_MM / 2:
        raise GunError(
            "the balls are nearly in one line, which cannot show how the gun is"
            " turned: move a ball out to the side"
        )
    behind = np.linalg.norm(points[1:].mean(axis=0) - points[0])
    if behind < MIN_BEHIND_MM:
        raise GunError(
            f"the other balls are only {behind:.0f} mm from the {names[0]} one at the"
            f" muzzle: move them back, {MIN_BEHIND_MM:.0f} mm at least"
        )
