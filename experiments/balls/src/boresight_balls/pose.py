"""Where the gun is and how it is turned, from its balls in one picture.

Lengths are in mm. The webcam is at 0 and looks along z, x is to the right
and y down in its picture. The gun's own z points back from the muzzle.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass

import numpy as np

from boresight_balls.finder import Spot, best_set, sets
from boresight_balls.gun import Gun

# How wide a typical laptop's webcam sees. The calibration finds the real one.
USUAL_VIEW_DEG = 70.0


@dataclass(frozen=True)
class Optics:
    """What turns millimetres into pixels."""

    focal: float  # px
    middle: tuple[float, float]  # px
    ball_mm: float  # diameter
    looks: float = 1.0  # how much bigger than that a ball looks
    size_error: float = 0.1  # how far apparent sizes can be trusted

    @staticmethod
    def usual(gun: Gun, size: tuple[int, int]) -> Optics:
        width, height = size
        focal = width / 2 / np.tan(np.radians(USUAL_VIEW_DEG / 2))
        return Optics(float(focal), ((width - 1) / 2, (height - 1) / 2), gun.ball_mm)


@dataclass(frozen=True)
class Seen:
    """The balls in one picture, in the order of the gun's names."""

    uv: np.ndarray  # (n, 2) px
    r: np.ndarray  # (n,) px
    there: np.ndarray  # (n,) which of them are seen

    @staticmethod
    def of(gun: Gun, spots: dict[str, Spot]) -> Seen:
        n = len(gun.names)
        uv, r, there = np.zeros((n, 2)), np.ones(n), np.zeros(n, bool)
        for i, name in enumerate(gun.names):
            if (spot := spots.get(name)) is not None:
                uv[i], r[i], there[i] = (spot.x, spot.y), spot.r, True
        return Seen(uv, r, there)


@dataclass(frozen=True)
class Pose:
    turn: np.ndarray  # (3, 3), from the gun to the webcam
    at: np.ndarray  # (3,) the muzzle ball
    cost: float


def rotations(vectors: np.ndarray) -> np.ndarray:
    """Rotation matrices (..., 3, 3) from rotation vectors (..., 3)."""
    angle = np.linalg.norm(vectors, axis=-1)[..., None, None]
    x, y, z = np.moveaxis(vectors, -1, 0)
    zero = np.zeros_like(x)
    cross = np.stack(
        [
            np.stack([zero, -z, y], -1),
            np.stack([z, zero, -x], -1),
            np.stack([-y, x, zero], -1),
        ],
        -2,
    )
    small = angle < 1e-6
    safe = np.where(small, 1.0, angle)
    a = np.where(small, 1.0, np.sin(safe) / safe)
    b = np.where(small, 0.5, (1 - np.cos(safe)) / safe**2)
    return np.eye(3) + a * cross + b * (cross @ cross)


UV_ERROR = 0.5  # px
# A pose is refused when a centre is further off than this, or a ball's size.
MOST_UV = 3.0
MOST_SIZE = 3.0  # times the size error
# The balls would hide each other behind the gun if it pointed further away.
MOST_TURNED_DEG = 75.0
NEAREST_MM, FURTHEST_MM = 300.0, 7000.0

_ROLLS = rotations(np.radians(np.arange(8) * 45.0)[:, None] * [0.0, 0.0, 1.0])


def solve(
    shape: np.ndarray, seen: Seen, optics: Optics, start: Pose | None = None
) -> Pose | None:
    """The pose that fits, or None when no sensible one does.

    Sizes count for little: they are too rough to give the depth, but they
    tell a gun turned one way from the same picture of a gun turned the other.
    """
    at = np.flatnonzero(seen.there)
    if len(at) < 3:
        return None
    shape, uv, r = shape[at], seen.uv[at], seen.r[at]
    f, middle = optics.focal, np.array(optics.middle)
    ball = optics.ball_mm / 2 * optics.looks

    if start is None:
        turn = _ROLLS.copy()
        z = f * ball / np.median(r)
        place = np.array([*((uv.mean(axis=0) - middle) / f * z), z])
        moved = place - turn @ shape.mean(axis=0)
    else:
        turn, moved = start.turn[None].copy(), start.at[None].copy()

    def off(turn, moved):
        q = np.einsum("sij,nj->sni", turn, shape) + moved[:, None]
        z = np.maximum(q[..., 2], 50.0)
        e_uv = (f * q[..., :2] / z[..., None] + middle - uv) / UV_ERROR
        e_size = (f * ball / z / r - 1) / optics.size_error
        return q, z, np.concatenate([e_uv, e_size[..., None]], -1)

    q, z, e = off(turn, moved)
    cost = (e**2).sum(axis=(1, 2))
    damping = np.full(len(turn), 1e-3)
    for _ in range(15):
        # d(error)/d(place of the ball), then through turning and moving.
        by_place = np.zeros((*z.shape, 3, 3))
        by_place[..., 0, 0] = by_place[..., 1, 1] = f / z / UV_ERROR
        by_place[..., :2, 2] = -f * q[..., :2] / z[..., None] ** 2 / UV_ERROR
        by_place[..., 2, 2] = -f * ball / z**2 / r / optics.size_error
        arm = q - moved[:, None]
        by_turn = np.zeros_like(by_place)
        by_turn[..., 0, 1], by_turn[..., 0, 2] = arm[..., 2], -arm[..., 1]
        by_turn[..., 1, 0], by_turn[..., 1, 2] = -arm[..., 2], arm[..., 0]
        by_turn[..., 2, 0], by_turn[..., 2, 1] = arm[..., 1], -arm[..., 0]
        slope = np.concatenate([by_place @ by_turn, by_place], -1)
        slope = slope.reshape(len(turn), -1, 6)
        flat = e.reshape(len(turn), -1, 1)
        square = np.swapaxes(slope, 1, 2) @ slope
        scale = np.einsum("sii->si", square)
        square = square + (damping[:, None] * scale + 1e-9)[..., None] * np.eye(6)
        step = -np.linalg.solve(square, np.swapaxes(slope, 1, 2) @ flat)[..., 0]
        new_turn = rotations(step[:, :3]) @ turn
        new_moved = moved + step[:, 3:]
        new_q, new_z, new_e = off(new_turn, new_moved)
        new_cost = (new_e**2).sum(axis=(1, 2))
        better = new_cost < cost
        gain = np.where(better, cost - new_cost, 0)
        turn[better], moved[better] = new_turn[better], new_moved[better]
        q[better], z[better], e[better] = new_q[better], new_z[better], new_e[better]
        cost = np.where(better, new_cost, cost)
        damping = np.where(better, damping / 5, damping * 10)
        if (gain < 1e-6 * (1 + cost)).all() and (better | (damping > 1e2)).all():
            break

    sensible = (
        (np.abs(e[..., :2]).max(axis=(1, 2)) * UV_ERROR < MOST_UV)
        & (np.abs(e[..., 2]).max(axis=1) < MOST_SIZE)
        & (turn[:, 2, 2] > np.cos(np.radians(MOST_TURNED_DEG)))
        & (moved[:, 2] > NEAREST_MM)
        & (moved[:, 2] < FURTHEST_MM)
    )
    if not sensible.any():
        return None
    best = np.where(sensible, cost, np.inf).argmin()
    return Pose(turn[best], moved[best], float(cost[best]))


class Tracker:
    """Follows the gun, and tells the finder which spots are its balls."""

    MOST_SETS = 12  # tried in one picture
    CERTAIN = 200.0  # how much worse the mirror image has to fit, in all

    def __init__(self, gun: Gun, size: tuple[int, int]) -> None:
        self._gun = gun
        self._size = size
        self.pose: Pose | None = None
        self.forget()

    def forget(self) -> None:
        """Back to the gun as the player measured it."""
        self._now = (self._gun.shapes, Optics.usual(self._gun, self._size))
        self._against = np.zeros(2)  # what speaks against each shape

    def use(self, shape: np.ndarray, optics: Optics) -> None:
        """What the calibration found out about the gun and the webcam."""
        self._now = ([shape], optics)

    def pick(self, found: dict[str, list[Spot]]) -> tuple[dict[str, Spot], bool]:
        """The spots that are the gun, and whether they fit its shape."""
        shapes, optics = self._now  # one read: another thread may change it
        best: tuple[dict[str, Spot], Pose] | None = None
        for i, spots in enumerate(self._likely(found)):
            if i == self.MOST_SETS or (best and len(spots) < len(best[0])):
                break
            pose = self._solve(shapes, optics, Seen.of(self._gun, spots))
            if pose is not None and (best is None or pose.cost < best[1].cost):
                best = spots, pose
        if best is None:
            self.pose = None
            return best_set(self._gun, found), False
        self.pose = best[1]
        return best[0], True

    def _solve(self, shapes, optics: Optics, seen: Seen) -> Pose | None:
        """Four balls could be the gun or its mirror image. Any three of them
        fit both, so which it is comes from the pictures that show all four."""
        if len(shapes) > 1:
            lead = self._against[1] - self._against[0]
            if abs(lead) > self.CERTAIN or not seen.there.all():
                shapes = shapes[:1] if lead >= 0 else shapes[1:]
        poses = []
        for shape in shapes:
            pose = solve(shape, seen, optics, self.pose)
            if pose is None:
                pose = solve(shape, seen, optics)
            poses.append(pose)
        if len(poses) > 1:
            self._against += [20.0 if p is None else min(p.cost, 20.0) for p in poses]
        return min(
            (pose for pose in poses if pose is not None),
            key=lambda pose: pose.cost,
            default=None,
        )

    def _likely(self, found) -> Iterator[dict[str, Spot]]:
        """Sets of three balls or more, the fullest and roundest first."""
        ranked = [(key, spots) for key, spots in sets(self._gun, found) if key[0] <= -3]
        ranked.sort(key=lambda item: item[0])
        return (spots for _, spots in ranked)
