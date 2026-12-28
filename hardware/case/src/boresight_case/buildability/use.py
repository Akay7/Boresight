"""Whether the finished gun has room for the one who uses it: a finger on
the trigger, a thumb on a button, the camera's view, a USB plug or cable.

Each `Use` is a space that grows with one size. `measure` grows it until it
meets a part, so a report says how much room there is, not only whether
there is enough.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence

import manifold3d as m3

from boresight_case.buildability.plan import Finding, Use, Vec
from boresight_case.buildability.reach import _bar, placed
from boresight_case.buildability.registry import Case, check
from boresight_case.mesh import intersection_volume, to_manifold
from boresight_case.optics import view_frustum

# From girth, the mean of 160 children aged 3 to 10: Ann Anat 2010, "Lengths,
# girths, and diameters of children's fingers from 3 to 10 years of age".
CHILD_FINGER = 15.0
FINGER_SPARE = 2.0  # to get in and out without pressing
THUMB = 20.0  # guess: a large thumb
TOUCH = 0.05  # mm^3 that count as touching


def _ball(at: Vec, d: float) -> m3.Manifold:
    return m3.Manifold.sphere(d / 2, 32).translate(list(at))


def view(camera: str, lens_front: Vec, reach: float = 60.0) -> Callable:
    """The camera's picture, `size` degrees wider each way."""
    return lambda size: to_manifold(
        view_frustum(camera, lens_front, reach, margin_deg=size)
    )


def across(face: Vec, travel: float, half: float = 40.0) -> Callable:
    """A finger `size` thick lying across the gun, in front of a trigger
    whose face is at `face` and pressed backward (-x) by `travel`."""

    def build(size: float) -> m3.Manifold:
        rod = m3.Manifold.cylinder(2 * half, size / 2, size / 2, 48, True)
        rod = rod.rotate([90, 0, 0]).translate(
            [face[0] + size / 2 + 0.05, face[1], face[2]]
        )
        return m3.Manifold.batch_hull([rod, rod.translate([-travel, 0, 0])])

    return build


def pressing(top: Vec, side: int, travel: float) -> Callable:
    """A fingertip `size` wide that comes from the side (+y or -y) and
    presses a button's `top` in by `travel`."""

    def build(size: float) -> m3.Manifold:
        # The pad that touches is half as wide as the finger behind it.
        pad = m3.Manifold.cylinder(size / 2, size / 4, size / 2, 48)
        tip = pad + m3.Manifold.cylinder(40.0, size / 2, size / 2, 48).translate(
            [0, 0, size / 2]
        )
        tip = tip.rotate([-90 * side, 0, 0])
        x, y, z = top
        return tip.translate([x, y - side * (travel - 0.05), z])

    return build


def along(path: Sequence[tuple[float, float]], wall: float = 0.0) -> Callable:
    """A cable `size` thick lying along `path` (x, z), against a wall at
    y = `wall`."""

    def build(size: float) -> m3.Manifold:
        y = wall + size / 2 + 0.01
        balls = [_ball((x, y, z), size) for x, z in path]
        pairs = zip(balls, balls[1:], strict=False)
        return m3.Manifold.batch_boolean(
            [m3.Manifold.batch_hull([a, b]) for a, b in pairs], m3.OpType.Add
        )

    return build


def beam(path: Sequence[Vec]) -> Callable:
    """A beam of light `size` wide along `path`."""

    def build(size: float) -> m3.Manifold:
        balls = [_ball(p, size) for p in path]
        pairs = zip(balls, balls[1:], strict=False)
        return m3.Manifold.batch_boolean(
            [m3.Manifold.batch_hull([a, b]) for a, b in pairs], m3.OpType.Add
        )

    return build


def usb_c(at: Vec, way: Vec, turn: float = 0.0) -> Callable:
    """The largest USB-C plug's grip in a port at `at`, with `size` clear all
    round it, coming from `way`."""

    def build(size: float) -> m3.Manifold:
        grip = _bar(0.05, 45.0, 12.35 + 2 * size, 6.5 + 2 * size)
        return placed(grip.rotate([0, 0, turn]), at, way)

    return build


def sight_line(top: float, x0: float, x1: float, width: float) -> Callable:
    """The way from an eye behind the gun, level with a front sight's `top`,
    to `size` below it, `width` wide."""
    return lambda size: m3.Manifold.cube([x1 - x0, width, size]).translate(
        [x0, -width / 2, top - size]
    )


def measure(
    use: Use, parts: Mapping[str, m3.Manifold]
) -> tuple[float, tuple[str, ...]]:
    """The most it can be, up to `use.most`, and what stops it there."""
    others = {n: m for n, m in parts.items() if n not in use.on}

    def meets(size: float) -> tuple[str, ...]:
        space = use.space(size)
        return tuple(
            n for n, m in others.items() if intersection_volume(space, m) > TOUCH
        )

    if not (stopped := meets(use.most)):
        return use.most, ()
    lo, hi = 0.0, use.most
    while hi - lo > 0.05:
        mid = (lo + hi) / 2
        if found := meets(mid):
            hi, stopped = mid, found
        else:
            lo = mid
    return math.floor(lo * 10 + 0.5) / 10, stopped


def measured(case: Case) -> list[tuple[Use, float, tuple[str, ...]]]:
    return [(u, *measure(u, case.subject.parts)) for u in case.subject.uses]


@check("use")
def use(case: Case) -> list[Finding]:
    """The finished gun has the room each use of it needs."""
    return [
        Finding(
            "use",
            (u.name, *stopped),
            f"has {size:g} {u.unit}, and needs {u.needs:g}",
        )
        for u, size, stopped in measured(case)
        if size < u.needs
    ]
