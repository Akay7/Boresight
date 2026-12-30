"""From shots at known targets to where the barrel meets the screen.

One fit finds the screen's place, the barrel's line in the gun, and what the
player could not measure well: the distances between the balls, the webcam's
focal length and how big the balls look.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations

import numpy as np
from scipy.optimize import least_squares

from boresight_balls.gun import Gun
from boresight_balls.pose import Optics, Pose, Seen, rotations, solve

Point = tuple[float, float]

# The two places have to be this far apart. Closer, and the player's own
# sighting errors decide where the screen seems to be.
APART_MM = 250.0

# How far off things are before the fit: the balls' places in the gun, the
# focal length and the balls' size, as shares, then a centre and a size
# averaged over a shot, and the player's sighting.
_SHAPE_MM, _FOCAL, _LOOKS = 4.0, 0.15, 0.1
_UV, _SIZE, _SIGHT_MM = 0.15, 0.03, 10.0
# And how far the usual gun and screen are from the real ones: the barrel from
# the muzzle ball, its slope, the screen's turn against the webcam in radians.
# The screen is about a metre from the webcam at most.
_LINE_MM, _SLOPE, _TURN = 50.0, 0.2, 0.5
# When the shots miss their targets by more than this after the fit, they
# were not aimed at them.
_MOST_MISS_MM, _MOST_MISS = 40.0, 0.04  # the larger one; a share of the width
# A distance is worth another look when the fit changes it by this much.
_RULER_MM = 10.0


class CalibrationError(ValueError):
    """The shots cannot be used. The message is for the player."""


class TooClose(CalibrationError):
    """The second place is not far enough from the first."""


@dataclass(frozen=True)
class Shot:
    target: Point  # as shares of the screen
    seen: Seen


@dataclass(frozen=True)
class Rig:
    """The gun, the webcam and the screen, as calibrated."""

    shape: np.ndarray  # (n, 3) mm
    optics: Optics
    screen_turn: np.ndarray  # (3, 3), from the screen to the webcam
    screen_at: np.ndarray  # (3,) the middle of the screen
    barrel: np.ndarray  # (4,) where the line crosses z = 0, and its slope
    screen_mm: Point

    def aim(self, pose: Pose) -> Point | None:
        """Where the barrel meets the screen, as shares of it. Outside 0 to 1
        it misses. None when it points away from the screen's plane."""
        x, y, ahead = _aims(
            pose.turn[None],
            pose.at[None],
            self.barrel,
            self.screen_turn,
            self.screen_at,
        )[0]
        if ahead <= 0:
            return None
        return x / self.screen_mm[0] + 0.5, y / self.screen_mm[1] + 0.5


def _aims(turn, at, barrel, screen_turn, screen_at) -> np.ndarray:
    """For each pose, where its line meets the screen in mm from the middle,
    and how far ahead of the muzzle that is."""
    start = np.array([barrel[0], barrel[1], 0.0])
    along = np.array([barrel[2], barrel[3], -1.0])
    start = (turn @ start + at - screen_at) @ screen_turn
    along = turn @ along @ screen_turn
    away = along[:, 2]
    away = np.where(np.abs(away) < 1e-6, 1e-6, away)
    ahead = -start[:, 2] / away
    return np.column_stack([(start + ahead[:, None] * along)[:, :2], ahead])


# The screen as the webcam sees it when both face the player squarely: the
# player's right is the webcam's left.
_FACING = np.diag([-1.0, 1.0, -1.0])


def calibrate(
    gun: Gun,
    places: tuple[list[Shot], list[Shot]],
    screen_mm: Point,
    picture: tuple[int, int],
) -> Rig:
    """Raises CalibrationError when the shots cannot be explained."""
    shots = [*places[0], *places[1]]
    usual = Optics.usual(gun, picture)
    fits = []
    for shape in gun.shapes:
        poses = [solve(shape, shot.seen, usual) for shot in shots]
        if all(pose is not None for pose in poses):
            fits.append(_fit(shape, shots, poses, screen_mm, usual))
    if not fits:
        raise CalibrationError("The balls do not fit the distances in the gun's file.")
    _, rig, at, misses = min(fits, key=lambda fit: fit[0])

    first = len(places[0])
    if np.linalg.norm(at[:first].mean(axis=0) - at[first:].mean(axis=0)) < APART_MM:
        raise TooClose("The two places were too close together.")
    if np.sqrt((misses**2).mean()) > max(_MOST_MISS_MM, _MOST_MISS * screen_mm[0]):
        raise CalibrationError(
            "The shots do not agree with each other: aim at each target's middle"
            " as carefully as you can."
        )
    return rig


def _fit(shape, shots: list[Shot], poses: list[Pose], screen_mm, usual: Optics):
    targets = (np.array([s.target for s in shots]) - 0.5) * screen_mm
    uv = np.array([s.seen.uv for s in shots])
    r = np.array([s.seen.r for s in shots])
    there = np.array([s.seen.there for s in shots])
    turn0 = np.array([p.turn for p in poses])
    at0 = np.array([p.at for p in poses])
    middle = np.array(usual.middle)
    n, count = len(shape), len(shots)

    def rough(g):
        """How far the lines are off, and how far this is from the usual.
        Ten shots leave some of it open, so what is usual counts."""
        aims = _aims(turn0, at0, g[:4], _FACING @ rotations(g[4:7]), g[7:10] * 1000)
        pull = [g[:2] / _LINE_MM, g[2:4] / _SLOPE, g[4:7] / _TURN, g[7:10]]
        return np.concatenate(
            [((aims[:, :2] - targets) / _SIGHT_MM).ravel(), np.concatenate(pull)]
        )

    starts = [
        np.array([0, 0, 0, 0, 0, yaw, 0, *place])
        for yaw in (-0.4, 0.0, 0.4)
        for place in ((0, -0.4, 0), (0, 0.4, 0))
    ]
    rough_fits = [least_squares(rough, start, max_nfev=60) for start in starts]
    g0 = min(rough_fits, key=lambda fit: fit.cost).x

    k = 3 * (n - 1)

    def unpack(x):
        moved = np.vstack([np.zeros(3), x[:k].reshape(-1, 3) * _SHAPE_MM])
        g = x[k + 2 : k + 12]
        v = x[k + 12 :].reshape(count, 6)
        return (
            shape + moved,
            usual.focal * np.exp(_FOCAL * x[k]),
            np.exp(_LOOKS * x[k + 1]),
            g,
            rotations(v[:, :3]) @ turn0,
            at0 + v[:, 3:] * 1000,
        )

    def errors(x):
        balls, focal, looks, g, turn, at = unpack(x)
        q = np.einsum("sij,nj->sni", turn, balls) + at[:, None]
        z = np.maximum(q[..., 2], 50.0)
        e_uv = (focal * q[..., :2] / z[..., None] + middle - uv)[there] / _UV
        size = focal * usual.ball_mm / 2 * looks / z / r - 1
        aims = _aims(turn, at, g[:4], _FACING @ rotations(g[4:7]), g[7:10] * 1000)
        pull = [g[:2] / _LINE_MM, g[2:4] / _SLOPE, g[4:7] / _TURN, g[7:10]]
        return np.concatenate(
            [
                e_uv.ravel(),
                size[there] / _SIZE,
                ((aims[:, :2] - targets) / _SIGHT_MM).ravel(),
                x[: k + 2],
                np.concatenate(pull),
            ]
        )

    x0 = np.concatenate([np.zeros(k + 2), g0, np.zeros(6 * count)])
    result = least_squares(errors, x0, x_scale="jac", max_nfev=40)
    balls, focal, looks, g, turn, at = unpack(result.x)
    screen_turn, screen_at = _FACING @ rotations(g[4:7]), g[7:10] * 1000
    misses = np.linalg.norm(
        _aims(turn, at, g[:4], screen_turn, screen_at)[:, :2] - targets, axis=1
    )
    optics = Optics(
        float(focal), usual.middle, usual.ball_mm, float(looks), size_error=0.06
    )
    rig = Rig(balls, optics, screen_turn, screen_at, g[:4], tuple(screen_mm))
    return result.cost, rig, at, misses


def distance_notes(gun: Gun, rig: Rig) -> tuple[str, ...]:
    """The distances that the calibration had to change a lot."""
    notes = []
    for (i, a), (j, b) in combinations(enumerate(gun.names), 2):
        fitted = float(np.linalg.norm(rig.shape[i] - rig.shape[j]))
        if abs(fitted - gun.distance(a, b)) > _RULER_MM:
            notes.append(
                f"{a}-{b} is {gun.distance(a, b):.0f} mm in the gun's file, but"
                f" {fitted:.0f} mm fits better: measure it again."
            )
    return tuple(notes)
