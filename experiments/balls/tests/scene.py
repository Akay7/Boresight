"""Draws what the webcam sees: a room, a player, and a gun with balls.

Lengths are in mm. The world is seen from the middle of the TV, looking at
the player as the webcam does: x right, y down, z towards the player. The
player faces the other way, so the TV's left side for them is at positive x.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np

TV = np.array([1210.0, 680.0])  # 55 inches
BALL_MM = 40.0
BARREL_MM = 30.0
SIZE = (1920, 1080)
FOCAL = 1370.0  # px, a 70 degree webcam

# Where the balls are in the gun: the muzzle at 0, z back to the player.
THREE = np.array([[0, 0, 0], [-70, -50, 220], [70, -50, 220]], float)
FOUR = np.array([*THREE, [0, 70, 140]], float)

# What a lit ball looks like at its rim, BGR.
PAINT = {
    "red": (40, 40, 230),
    "orange": (30, 120, 240),
    "yellow": (40, 210, 235),
    "green": (60, 220, 50),
    "cyan": (220, 210, 40),
    "blue": (235, 90, 30),
    "purple": (230, 40, 130),
    "magenta": (200, 40, 230),
}


def turned(yaw: float, pitch: float, roll: float) -> np.ndarray:
    """A rotation from degrees about y, then x, then z."""
    y, x, z = (
        cv2.Rodrigues(np.radians(angle) * np.array(axis, float))[0]
        for angle, axis in ((yaw, (0, 1, 0)), (pitch, (1, 0, 0)), (roll, (0, 0, 1)))
    )
    return y @ x @ z


@dataclass
class Webcam:
    """Below the TV and tilted up a little."""

    at: np.ndarray = field(default_factory=lambda: np.array([50.0, 450.0, 80.0]))
    axes: np.ndarray = field(default_factory=lambda: turned(0, 8, 0))
    focal: float = FOCAL
    size: tuple[int, int] = SIZE

    def sees(self, points: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Pixel centres and ball radii in pixels."""
        local = (np.asarray(points, float) - self.at) @ self.axes
        middle = (np.array(self.size) - 1) / 2
        scale = self.focal / local[:, 2]
        return local[:, :2] * scale[:, None] + middle, scale * BALL_MM / 2


def aimed(shape, target, muzzle, roll=0.0) -> np.ndarray:
    """The balls of a gun at `muzzle` that points at a place on the TV, as
    the player sees it: (0, 0) is the top left. The barrel is 30 mm below the
    muzzle ball."""
    spot = np.array([(0.5 - target[0]) * TV[0], (target[1] - 0.5) * TV[1], 0.0])
    back = np.asarray(muzzle, float) - spot
    back /= np.linalg.norm(back)
    right = np.cross([0, 1, 0], back)
    right /= np.linalg.norm(right)
    axes = np.stack([right, np.cross(back, right), back], axis=1)
    balls = np.asarray(shape) - [0, BARREL_MM, 0]
    return balls @ (axes @ turned(0, 0, roll)).T + muzzle


def room(size=SIZE, light: float = 1.0, extra=()) -> np.ndarray:
    """A wall, a shelf, a sofa and a warm lamp. `extra` holds coloured things
    as (centre, radius, BGR)."""
    width, height = size
    s = width / 1920
    rows = np.linspace(95, 60, height)[:, None, None]
    picture = np.repeat(rows * [0.92, 0.97, 1.0], width, axis=1).astype(np.float32)

    def box(x0, y0, x1, y1, colour):
        cv2.rectangle(
            picture,
            (round(x0 * s), round(y0 * s)),
            (round(x1 * s), round(y1 * s)),
            colour,
            -1,
        )

    box(0, 760, 1920, 1080, (45, 55, 70))
    box(1400, 200, 1850, 560, (40, 60, 95))
    for i, colour in enumerate(
        [(120, 60, 40), (50, 50, 140), (60, 120, 60), (40, 130, 150), (110, 110, 110)]
    ):
        box(1420 + 80 * i, 300, 1480 + 80 * i, 540, colour)
    for centre, radius, colour in extra:
        cv2.circle(picture, tuple(map(round, centre)), radius, colour, -1, cv2.LINE_AA)
    return (picture * light).astype(np.float32)


def player(picture: np.ndarray, x: float, light: float = 1.0) -> None:
    """Somebody in a dark blue shirt, in the middle of the picture."""
    s = picture.shape[1] / 1920

    def oval(cx, cy, a, b, colour):
        colour = tuple(light * c for c in colour)
        centre = (round((x + cx) * s), round(cy * s))
        axes = (round(a * s), round(b * s))
        cv2.ellipse(picture, centre, axes, 0, 0, 360, colour, -1, cv2.LINE_AA)

    oval(0, 900, 260, 420, (95, 60, 45))
    oval(0, 370, 85, 115, (110, 140, 190))
    oval(40, 620, 60, 45, (110, 140, 190))  # the hands


def _ball(picture, centre, radius, colour, lit: bool, light: float) -> None:
    pad = int(np.ceil(radius * 3 + 4))
    x0, y0 = (int(np.floor(c)) - pad for c in centre)
    n = 2 * pad + 1
    height, width = picture.shape[:2]
    if x0 < 0 or y0 < 0 or x0 + n > width or y0 + n > height:
        return
    fine = 4  # samples a pixel, each way
    steps = (np.arange(n * fine) + 0.5) / fine - 0.5
    dx = steps[None, :] + x0 - centre[0]
    dy = steps[:, None] + y0 - centre[1]
    away = np.hypot(dx, dy) / radius
    colour = np.array(colour, float)
    if lit:
        # Too bright for the webcam in the middle, its colour at the rim.
        white = np.clip(1.6 - 2.2 * away, 0, 1)[..., None]
        ball = colour * (1 - white) + 255 * white
        glow = 0.22 * np.exp(-np.maximum(away - 1, 0) * 2.5)[..., None] * colour
    else:
        # Painted, under a lamp above and to the left, with a shiny spot.
        up = np.sqrt(np.maximum(1 - away**2, 0))
        shade = np.clip(-0.35 * dx / radius - 0.55 * dy / radius + 0.76 * up, 0, 1)
        shine = np.exp(-((dx / radius + 0.3) ** 2 + (dy / radius + 0.4) ** 2) / 0.02)
        ball = (
            light * (colour * (0.3 + 0.7 * shade)[..., None]) + 150 * shine[..., None]
        )
        glow = np.zeros((*away.shape, 1))
    inside = (away <= 1)[..., None]
    patch = picture[y0 : y0 + n, x0 : x0 + n]
    behind = np.repeat(np.repeat(patch, fine, axis=0), fine, axis=1)
    drawn = np.where(inside, ball, behind + glow)
    patch[:] = drawn.reshape(n, fine, n, fine, 3).mean(axis=(1, 3))


def photograph(
    picture: np.ndarray,
    centres=(),
    radii=(),
    colours=(),
    *,
    lit: bool = True,
    light: float = 1.0,
    blur: float = 0.7,
    moving: float = 0.0,
    noise: float = 3.0,
    seed: int = 0,
    jpeg: bool = True,
) -> np.ndarray:
    """The picture with balls in it, as the webcam delivers it: blurred by
    the lens and by `moving` pixels of movement, noisy, and compressed."""
    picture = picture.copy()
    for centre, radius, colour in zip(centres, radii, colours, strict=True):
        _ball(picture, centre, radius, PAINT.get(colour, colour), lit, light)
    if blur:
        picture = cv2.GaussianBlur(picture, (0, 0), blur)
    if moving >= 1:
        n = 2 * int(np.ceil(moving / 2)) + 1
        kernel = np.maximum(
            0, np.minimum(1, moving / 2 + 0.5 - np.abs(np.arange(n) - n // 2))
        )
        picture = cv2.filter2D(picture, -1, (kernel / kernel.sum())[None])
    if noise:
        # One slice of a prepared field: a new one for each picture is slow.
        picture = picture + np.float32(noise) * _noise(picture.shape, seed)
    picture = cv2.convertScaleAbs(np.maximum(picture, 0))
    if jpeg:  # colour at half the resolution, as webcams send it
        picture = cv2.imdecode(cv2.imencode(".jpg", picture, JPEG)[1], cv2.IMREAD_COLOR)
    return picture


JPEG = [
    cv2.IMWRITE_JPEG_QUALITY,
    85,
    cv2.IMWRITE_JPEG_SAMPLING_FACTOR,
    cv2.IMWRITE_JPEG_SAMPLING_FACTOR_420,
]
_FIELD = np.random.default_rng(1).normal(size=(1400, 2300, 3)).astype(np.float32)


def _noise(shape, seed: int) -> np.ndarray:
    y, x = np.random.default_rng(seed).integers(0, (300, 300))
    return _FIELD[y : y + shape[0], x : x + shape[1]]
