"""Finds the gun's balls in the webcam's pictures.

First it learns, in the player's own room, what each ball looks like. Then it
follows them. Places are in pixels of the full picture; the search itself
runs on a picture half that size.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from itertools import combinations, product

import cv2
import numpy as np

from boresight_balls.gun import COLOURS, Gun, listed

HALF = 2
# Balls whose hues are closer than this get mixed up as the light changes.
APART_DEG = 25.0


@dataclass(frozen=True)
class Spot:
    """Something round in a ball's colour."""

    x: float
    y: float
    r: float
    round: float  # how much of its edge lies on a circle, 0 to 1
    hue: float = 0.0


@dataclass(frozen=True)
class Colour:
    """How the webcam sees one ball. Saturation and value are 0 to 255."""

    name: str
    hue: float  # degrees
    spread: float  # how far from `hue` still counts
    saturation: float  # the least that counts
    value: float  # the least that counts
    axis: np.ndarray  # what sets the colour apart from grey, BGR, length 1
    lit: bool  # glows, with a white middle


def hue_gap(a, b):
    """Degrees between two hues, the short way round."""
    return np.abs((np.asarray(a) - b + 180) % 360 - 180)


def _hsv(half: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(half, cv2.COLOR_BGR2HSV_FULL)


def _shrink(frame: np.ndarray) -> np.ndarray:
    size = (frame.shape[1] // HALF, frame.shape[0] // HALF)
    return cv2.resize(frame, size, interpolation=cv2.INTER_AREA)


def _mask(hsv: np.ndarray, hue: float, spread: float, s: float, v: float):
    """The pixels of this colour. OpenCV keeps the hue in 256 steps, and red
    is at both ends."""
    low, high = round((hue - spread) * 256 / 360), round((hue + spread) * 256 / 360)
    mask = None
    for turn in (-256, 0, 256):
        a, b = max(0, low + turn), min(255, high + turn)
        if a <= b:
            part = cv2.inRange(hsv, (a, s, v), (b, 255, 255))
            mask = part if mask is None else cv2.bitwise_or(mask, part)
    return mask


def _spots(hsv, hue: float, spread: float, s: float, v: float, only=None):
    """Centre and radius of everything roundish in this colour, the roundest
    first.

    A ball in front of a shirt of its own colour runs into it. The ball is
    usually brighter, so brighter limits are tried as well.
    """
    found: list[tuple[float, float, float, float]] = []
    for limit in (v + (255 - v) * part for part in (0, 0.1, 0.25, 0.5)):
        mask = _mask(hsv, hue, spread, s, limit)
        if only is not None:
            mask = cv2.bitwise_and(mask, only)
        for blob in _blobs(mask):
            same = [
                old
                for old in found
                if np.hypot(old[1] - blob[1], old[2] - blob[2]) < 0.5 * old[3]
            ]
            # The same ball again, a little smaller at the brighter limit.
            if any(old[0] > blob[0] - 0.1 for old in same):
                continue
            found = [old for old in found if old not in same] + [blob]
    found.sort(reverse=True)
    return [blob[1:] for blob in found]


def _blobs(mask: np.ndarray) -> list[tuple[float, float, float, float]]:
    """Roundness, centre and radius of the shapes in a mask. The middle of a
    lit ball is white, not coloured, so outlines are filled."""
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    outlines, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    found = []
    for outline in outlines:
        if len(outline) < 8:
            continue
        (x, y), around = cv2.minEnclosingCircle(outline)
        # The outline runs through the middle of the pixels at the edge.
        area = cv2.contourArea(outline) + len(outline) / 2 + 1
        full = area / (np.pi * (around + 0.5) ** 2)
        if full > 0.45:
            found.append((full, x, y, float(np.sqrt(area / np.pi))))
    return found


_RAYS = 48
_ANGLES = np.arange(_RAYS) * 2 * np.pi / _RAYS
_COS, _SIN = np.cos(_ANGLES), np.sin(_ANGLES)
_STEP = 0.25  # px along a ray
FITS = 0.45  # the least share of the edge that lies on the circle


def fit_circle(
    frame: np.ndarray, x: float, y: float, r: float, axis: np.ndarray, lit: bool
) -> Spot | None:
    """The circle at the edge of a ball near (x, y), or None."""
    spot = _fit_once(frame, x, y, r, axis, lit, fits=0.3)
    if spot is None:
        return None
    if np.hypot(spot.x - x, spot.y - y) > 0.1 * r or abs(spot.r - r) > 0.15 * r:
        # The start was poor, as on a ball with a dark side: go again from here.
        return _fit_once(frame, spot.x, spot.y, spot.r, axis, lit)
    return spot if spot.round >= FITS else None


def _fit_once(
    frame: np.ndarray,
    x: float,
    y: float,
    r: float,
    axis: np.ndarray,
    lit: bool,
    fits: float = FITS,
) -> Spot | None:
    """One round of `fit_circle`.

    Rays run outwards from the middle. On each, the edge is where the colour
    falls off fastest, which is right in spite of the glow around a lit ball.
    An unlit ball has a dark side with little colour, so there the colour is
    measured against the brightness.
    """
    if r < 2.5:
        return None
    pad = int(np.ceil(2.1 * r + 5))
    x0, y0 = round(x) - pad, round(y) - pad
    if x0 < 0 or y0 < 0:
        # Rare enough at the picture's edge to just shift the crop.
        x0, y0 = max(0, x0), max(0, y0)
    crop = frame[y0 : y0 + 2 * pad + 1, x0 : x0 + 2 * pad + 1]
    if min(crop.shape[:2]) < 2 * r:
        return None
    colour = crop.astype(np.float32) @ axis.astype(np.float32)
    colour = cv2.GaussianBlur(colour, (0, 0), 0.8)
    if not lit:
        bright = cv2.GaussianBlur(crop.max(axis=2).astype(np.float32), (0, 0), 0.8)
        colour *= 255 / (bright + 25)  # 25: black has no colour, only noise

    away = np.arange(0.45 * r, 2 * r + 2, _STEP, dtype=np.float32)
    map_x = (x - x0 + _COS[:, None] * away).astype(np.float32)
    map_y = (y - y0 + _SIN[:, None] * away).astype(np.float32)
    rays = cv2.remap(
        colour, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE
    )
    # How much the colour falls over about 2 px.
    k = round(1 / _STEP)
    fall = rays[:, : -2 * k] - rays[:, 2 * k :]
    height = fall.max(axis=1)
    good = height > 0.2 * np.percentile(height, 85)
    if height.max() < 6 or good.sum() < _RAYS / 3:
        return None
    # A shirt or a face behind the ball has edges too. So each ray offers all
    # its steep places, and takes the one nearest to the circle so far.
    steep = fall >= 0.5 * height[:, None]
    steep[:, 1:-1] &= (fall[:, 1:-1] >= fall[:, :-2]) & (fall[:, 1:-1] >= fall[:, 2:])
    middles = away[k:-k]
    cx, cy, radius = 0.0, 0.0, float(np.median(middles[fall.argmax(axis=1)[good]]))
    for _ in range(6):
        side = cx * _SIN - cy * _COS
        reach = cx * _COS + cy * _SIN + np.sqrt(np.maximum(radius**2 - side**2, 0))
        at = np.where(steep, np.abs(middles - reach[:, None]), np.inf).argmin(axis=1)
        # The middle of the fall, finer than the steps.
        near = np.clip(at[:, None] + np.arange(-k, k + 1), 0, fall.shape[1] - 1)
        weight = np.maximum(np.take_along_axis(fall, near, axis=1), 0) ** 2
        edge = (weight * middles[near]).sum(axis=1) / np.maximum(
            weight.sum(axis=1), 1e-6
        )
        px, py = _COS * edge, _SIN * edge
        off = np.abs(np.hypot(px - cx, py - cy) - radius)
        # Leaves out what a hand or another ball covers.
        limit = max(0.8, 3 * np.median(off[good]))
        weights = good * np.maximum(1 - (off / limit) ** 2, 0) ** 2
        if weights.sum() < 5:
            return None
        design = np.stack([px, py, np.ones(_RAYS)], axis=1)
        w = design * weights[:, None]
        try:
            a, b, c = np.linalg.solve(w.T @ design, w.T @ (px**2 + py**2))
        except np.linalg.LinAlgError:
            return None
        cx, cy = a / 2, b / 2
        radius = np.sqrt(max(c + cx**2 + cy**2, 1e-6))
    off = np.abs(np.hypot(px - cx, py - cy) - radius)
    share = (good & (off < max(0.8, 0.1 * r))).mean()
    if share < fits or not 0.5 * r < radius < 1.9 * r or np.hypot(cx, cy) > r:
        return None
    return Spot(x + cx, y + cy, float(radius), float(share))


def fits_gun(gun: Gun, spots: dict[str, Spot]) -> bool:
    """Whether these can be balls of one gun: about the same size, and no
    further apart than on the gun. Seen at an angle they look closer."""
    for (a, p), (b, q) in combinations(spots.items(), 2):
        if max(p.r, q.r) > 1.6 * min(p.r, q.r):
            return False
        gap = np.hypot(p.x - q.x, p.y - q.y)
        reach = gun.distance(a, b) / gun.ball_mm * (p.r + q.r)
        if gap > 1.3 * reach or gap < 0.3 * (p.r + q.r) / 2:
            return False
    return True


def sets(gun: Gun, found: dict[str, list[Spot]], cost=None):
    """Every choice of one spot a ball that fits the gun, with a key that is
    lower for the better ones: more balls first, then rounder ones."""
    cost = cost or (lambda name, spot: -spot.round)
    names = [name for name in gun.names if found.get(name)]
    for picked in product(*([*found[name], None] for name in names)):
        spots = {n: s for n, s in zip(names, picked, strict=True) if s is not None}
        if fits_gun(gun, spots):
            yield (-len(spots), sum(cost(n, s) for n, s in spots.items())), spots


def best_set(gun: Gun, found: dict[str, list[Spot]], cost=None) -> dict[str, Spot]:
    """One spot a ball, as many as there are that fit the gun together."""
    return min(sets(gun, found, cost), key=lambda item: item[0])[1]


class Learner:
    """Learns the balls' colours: first pictures without the gun, then
    pictures with it."""

    # How far from its name's hue a ball may be. Lit balls and webcams differ.
    NEAR_NAME_DEG = 45.0
    CHANGED = 28  # how much a pixel differs from the room, of 255
    LEAST = (80, 45)  # saturation and value
    NEEDED = 15  # pictures that agree
    KEPT = 4  # candidates a colour

    def __init__(self, gun: Gun) -> None:
        self._gun = gun
        self._sum: np.ndarray | None = None
        self._count = 0
        self._room: np.ndarray | None = None
        self._seen: deque[dict[str, tuple]] = deque(maxlen=self.NEEDED)
        self._gaps = 0  # pictures in a row without all the balls
        self.spots: dict[str, Spot] = {}
        self.problem = ""
        self._alike = ""  # stays up until the colours are judged again
        self.colours: list[Colour] | None = None

    def add_room(self, frame: np.ndarray) -> None:
        half = _shrink(frame).astype(np.float32)
        self._sum = half if self._sum is None else self._sum + half
        self._count += 1

    def room(self) -> np.ndarray:
        """The room without the gun, at half size."""
        if self._room is None:
            assert self._sum is not None, "add_room comes first"
            self._room = np.rint(self._sum / self._count).astype(np.uint8)
        return self._room

    def look(self, frame: np.ndarray) -> None:
        """One picture with the gun. Sets `colours` when it has seen enough,
        and `problem` to what is in the way until then."""
        half = _shrink(frame)
        hsv = _hsv(half)
        new = cv2.absdiff(half, self.room()).max(axis=2) > self.CHANGED
        new = cv2.dilate(new.astype(np.uint8) * 255, np.ones((3, 3), np.uint8))
        found = {
            name: self._candidates(frame, half, hsv, new, COLOURS[name])
            for name in self._gun.names
        }
        spots = best_set(
            self._gun,
            {name: [spot for spot, _ in each] for name, each in found.items()},
            lambda name, spot: hue_gap(spot.hue, COLOURS[name]) / 45 - spot.round,
        )
        self.spots = spots
        missing = [name for name in self._gun.names if name not in spots]
        if missing:
            self._gaps += 1
            if self._gaps >= 10:  # not just a bad picture or two
                self._seen.clear()
            balls = "ball" if len(missing) == 1 else "balls"
            self.problem = f"Cannot find the {listed(missing)} {balls}."
            return
        self._gaps = 0
        pixels = {
            name: next(p for spot, p in found[name] if spot is spots[name])
            for name in spots
        }
        if self._seen and any(
            hue_gap(spots[n].hue, self._seen[-1][n][0]) > 15 for n in spots
        ):
            self._seen.clear()
        self._seen.append({n: (spots[n].hue, pixels[n]) for n in spots})
        self.problem = self._alike
        if len(self._seen) == self.NEEDED:
            self._finish()

    def _candidates(self, frame, half, hsv, new, hue):
        look = (hsv, hue, self.NEAR_NAME_DEG, *self.LEAST)
        mask = cv2.bitwise_and(_mask(*look), new)
        found = []
        for x, y, r in _spots(*look, only=new)[: 2 * self.KEPT]:
            if r < 2.5:
                continue
            around = np.zeros_like(mask)
            cv2.circle(around, (round(x), round(y)), round(r + 1), 255, -1)
            own = cv2.bitwise_and(mask, around) > 0
            bgr, pixels = half[own].astype(float), hsv[own].astype(float)
            axis, lit = _axis(bgr), _glows(hsv, x, y, r)
            at = ((v + 0.5) * HALF - 0.5 for v in (x, y))
            spot = fit_circle(frame, *at, r * HALF, axis, lit)
            if spot is None:
                continue
            turn = np.radians(pixels[:, 0] * 360 / 256)
            middle = np.degrees(np.angle(np.exp(1j * turn).mean())) % 360
            found.append(
                (Spot(spot.x, spot.y, spot.r, spot.round, middle), (bgr, pixels, lit))
            )
            if len(found) == self.KEPT:
                break
        return found

    def _finish(self) -> None:
        looks = {}
        for name in self._gun.names:
            bgr = np.concatenate([seen[name][1][0] for seen in self._seen])
            hsv = np.concatenate([seen[name][1][1] for seen in self._seen])
            hues = hsv[:, 0] * 360 / 256
            middle = np.degrees(np.angle(np.exp(1j * np.radians(hues)).mean())) % 360
            spread = np.percentile(hue_gap(hues, middle), 90)
            lit = sum(seen[name][1][2] for seen in self._seen) > len(self._seen) / 2
            looks[name] = (middle, spread, hsv, _axis(bgr), lit)

        close = [
            f"the {a} and the {b} ball"
            for a, b in combinations(looks, 2)
            if hue_gap(looks[a][0], looks[b][0]) < APART_DEG
        ]
        if close:
            self._seen.clear()
            self.problem = self._alike = (
                f"The webcam sees {listed(close)} in nearly the same colour."
                " Change one of them for another colour."
            )
            return
        self.problem = self._alike = ""
        self.colours = []
        for name, (hue, spread, hsv, axis, lit) in looks.items():
            gaps = [hue_gap(hue, looks[other][0]) for other in looks if other != name]
            self.colours.append(
                Colour(
                    name,
                    float(hue),
                    float(min(max(12, 1.5 * spread), min(gaps) / 2, 30)),
                    float(max(60, 0.6 * np.percentile(hsv[:, 1], 10))),
                    float(max(40, 0.5 * np.percentile(hsv[:, 2], 10))),
                    axis,
                    lit,
                )
            )


def _axis(bgr: np.ndarray) -> np.ndarray:
    colour = np.median(bgr, axis=0)
    axis = colour - colour.mean()
    return axis / max(np.linalg.norm(axis), 1e-6)


def _glows(hsv: np.ndarray, x: float, y: float, r: float) -> bool:
    """Whether a ball is whiter in the middle than at its rim, as a light in
    it makes it. The shiny spot of an unlit ball is small and off the middle."""
    height, width = hsv.shape[:2]
    ys, xs = np.ogrid[:height, :width]
    x0, x1 = max(0, int(x - r)), min(width, int(x + r) + 2)
    y0, y1 = max(0, int(y - r)), min(height, int(y + r) + 2)
    away = np.hypot(xs[:, x0:x1] - x, ys[y0:y1] - y) / r
    saturation = hsv[y0:y1, x0:x1, 1]
    middle = np.median(saturation[away < 0.4])
    return bool(middle < 0.7 * np.median(saturation[(away > 0.6) & (away < 0.95)]))


class Finder:
    """Follows the balls from picture to picture."""

    KEPT = 3  # candidates a colour

    def __init__(
        self,
        gun: Gun,
        colours: list[Colour],
        room: np.ndarray,
        pick: Callable[[dict[str, list[Spot]]], tuple[dict[str, Spot], bool]]
        | None = None,
    ) -> None:
        """`pick` chooses among the candidates, and says whether it is sure
        of its choice. When it is not, the whole picture is searched."""
        self._pick = pick or (lambda found: (best_set(gun, found), True))
        self._colours = {colour.name: colour for colour in colours}
        # Things in the room that look like a ball, and stay where they are.
        hsv = _hsv(room)
        self._room = {c.name: self._search(hsv, c) for c in colours}
        self._last: dict[str, Spot] = {}
        self._before: dict[str, Spot] = {}

    def follow(self, frame: np.ndarray) -> dict[str, Spot]:
        """The balls in this picture, by name. A ball that cannot be seen is
        not in it."""
        found = {name: self._near(frame, self._colours[name]) for name in self._last}
        spots, sure = self._pick(found)
        missing = [name for name in self._colours if not sure or name not in spots]
        if missing:
            hsv = _hsv(_shrink(frame))
            for name in missing:
                colour = self._colours[name]
                blobs = [
                    blob
                    for blob in self._search(hsv, colour)
                    if not self._in_room(name, blob)
                ]
                # What was near goes first, and is not listed twice.
                near = found.get(name, [])
                far = [
                    spot
                    for spot in self._fit(frame, colour, blobs)
                    if all(np.hypot(spot.x - n.x, spot.y - n.y) > n.r for n in near)
                ]
                found[name] = near + far
            spots, _ = self._pick(found)
        self._before, self._last = self._last, spots
        return spots

    def _search(self, hsv: np.ndarray, c: Colour) -> list[tuple[float, float, float]]:
        """Roundish spots of this colour, in pixels of the full picture."""
        return [
            ((x + 0.5) * HALF - 0.5, (y + 0.5) * HALF - 0.5, r * HALF)
            for x, y, r in _spots(hsv, c.hue, c.spread, c.saturation, c.value)
        ]

    def _in_room(self, name: str, blob: tuple[float, float, float]) -> bool:
        x, y, r = blob
        return any(
            np.hypot(x - rx, y - ry) < 0.5 * rr and 0.6 < r / rr < 1.6
            for rx, ry, rr in self._room[name]
        )

    def _near(self, frame: np.ndarray, colour: Colour) -> list[Spot]:
        """The ball close to where it should be by now."""
        last = self._last[colour.name]
        x, y = last.x, last.y
        if (before := self._before.get(colour.name)) is not None:
            x, y = 2 * x - before.x, 2 * y - before.y
        reach = max(4 * last.r, 40.0)
        height, width = frame.shape[:2]
        # On even pixels, so that halving it lines up with the full picture.
        x0 = int(np.clip(x - reach, 0, width - 8)) // HALF * HALF
        y0 = int(np.clip(y - reach, 0, height - 8)) // HALF * HALF
        crop = frame[y0 : int(y + reach) + 1, x0 : int(x + reach) + 1]
        if min(crop.shape[:2]) < 8:
            return []
        blobs = [
            (bx + x0, by + y0, r)
            for bx, by, r in self._search(_hsv(_shrink(crop)), colour)
            if 0.5 < r / last.r < 2
        ]
        blobs.sort(key=lambda blob: np.hypot(blob[0] - x, blob[1] - y))
        return self._fit(frame, colour, blobs)

    def _fit(self, frame, colour: Colour, blobs) -> list[Spot]:
        spots = []
        for x, y, r in blobs[: 2 * self.KEPT]:
            spot = fit_circle(frame, x, y, r, colour.axis, colour.lit)
            if spot is not None:
                spots.append(spot)
                if len(spots) == self.KEPT:
                    break
        return spots
