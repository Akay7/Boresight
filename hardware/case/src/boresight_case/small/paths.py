"""Paths in the side view: wire routes, the cable's path and the lines cut
into the faces. A path is a polyline in (x, z); its corners are rounded to
a radius, and solids are swept along the result."""

from __future__ import annotations

import math
from collections.abc import Sequence

from build123d import (
    Circle,
    Edge,
    Face,
    Line,
    Part,
    Plane,
    Pos,
    Rectangle,
    ThreePointArc,
    Transition,
    Wire,
    sweep,
)

Point = tuple[float, float]


def _unit(a: Point, b: Point) -> Point:
    d = math.dist(a, b)
    return ((b[0] - a[0]) / d, (b[1] - a[1]) / d)


def segments(points: Sequence[Point], radius: float) -> list[tuple]:
    """The polyline with each corner replaced by a tangent arc of
    `radius`: ("line", a, b) and ("arc", a, mid, b, turn) pieces."""
    pts = list(points)
    # How much of the straight before and after it each corner's arc takes.
    takes = [0.0] * len(pts)
    for i in range(1, len(pts) - 1):
        d1, d2 = _unit(pts[i - 1], pts[i]), _unit(pts[i], pts[i + 1])
        cos = max(-1.0, min(1.0, d1[0] * d2[0] + d1[1] * d2[1]))
        takes[i] = radius * math.tan(math.acos(cos) / 2)
    for i in range(1, len(pts)):
        if takes[i - 1] + takes[i] > math.dist(pts[i - 1], pts[i]) + 1e-6:
            p = pts[i] if takes[i] >= takes[i - 1] else pts[i - 1]
            raise ValueError(f"the corner at {p} is too tight for a {radius} mm bend")
    out: list[tuple] = []
    start = pts[0]
    for p0, p1, p2 in zip(pts, pts[1:], pts[2:], strict=False):
        d1, d2 = _unit(p0, p1), _unit(p1, p2)
        cos = max(-1.0, min(1.0, d1[0] * d2[0] + d1[1] * d2[1]))
        turn = math.acos(cos)
        if turn < 1e-6:
            continue
        t = radius * math.tan(turn / 2)
        a = (p1[0] - d1[0] * t, p1[1] - d1[1] * t)
        b = (p1[0] + d2[0] * t, p1[1] + d2[1] * t)
        bis = _unit((0.0, 0.0), (d2[0] - d1[0], d2[1] - d1[1]))
        k = radius / math.cos(turn / 2) - radius
        mid = (p1[0] + bis[0] * k, p1[1] + bis[1] * k)
        if math.dist(start, a) > 1e-6:
            out.append(("line", start, a))
        out.append(("arc", a, mid, b, turn))
        start = b
    out.append(("line", start, pts[-1]))
    return out


def length(points: Sequence[Point], radius: float) -> float:
    total = 0.0
    for s in segments(points, radius):
        if s[0] == "line":
            total += math.dist(s[1], s[2])
        else:
            total += radius * s[4]
    return total


def total_turn(points: Sequence[Point]) -> float:
    """The sum of the angles the path turns through, in degrees."""
    out = 0.0
    for p0, p1, p2 in zip(points, points[1:], points[2:], strict=False):
        d1, d2 = _unit(p0, p1), _unit(p1, p2)
        out += math.degrees(
            math.acos(max(-1.0, min(1.0, d1[0] * d2[0] + d1[1] * d2[1])))
        )
    return out


def sampled(points: Sequence[Point], radius: float, step: float = 0.5) -> list[Point]:
    """Points along the rounded path, no more than `step` apart."""
    out = [points[0]]
    for s in segments(points, radius):
        if s[0] == "line":
            a, b = s[1], s[2]
            n = max(1, math.ceil(math.dist(a, b) / step))
            out += [
                (a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n)
                for i in range(1, n + 1)
            ]
        else:
            out += _arc_points(s, radius, step)
    return out


def _arc_points(s: tuple, radius: float, step: float) -> list[Point]:
    _, a, mid, b, turn = s
    n = max(2, math.ceil(radius * turn / step))
    # The circle through a, mid, b.
    ax, az = a
    bx, bz = b
    mx, mz = mid
    d = 2 * (ax * (mz - bz) + mx * (bz - az) + bx * (az - mz))
    ux = (
        (ax**2 + az**2) * (mz - bz)
        + (mx**2 + mz**2) * (bz - az)
        + (bx**2 + bz**2) * (az - mz)
    ) / d
    uz = (
        (ax**2 + az**2) * (bx - mx)
        + (mx**2 + mz**2) * (ax - bx)
        + (bx**2 + bz**2) * (mx - ax)
    ) / d
    t0 = math.atan2(az - uz, ax - ux)
    t1 = math.atan2(bz - uz, bx - ux)
    tm = math.atan2(mz - uz, mx - ux)
    # Go the way that passes mid.
    span = (t1 - t0) % (2 * math.pi)
    if not ((tm - t0) % (2 * math.pi)) < span:
        span -= 2 * math.pi
    return [
        (
            ux + radius * math.cos(t0 + span * i / n),
            uz + radius * math.sin(t0 + span * i / n),
        )
        for i in range(1, n + 1)
    ]


def _extend(points: Sequence[Point], by: float) -> list[Point]:
    """The polyline lengthened by `by` at both ends, along its end segments."""
    pts = list(points)
    d0 = _unit(pts[1], pts[0])
    d1 = _unit(pts[-2], pts[-1])
    pts[0] = (pts[0][0] + d0[0] * by, pts[0][1] + d0[1] * by)
    pts[-1] = (pts[-1][0] + d1[0] * by, pts[-1][1] + d1[1] * by)
    return pts


def _wire(points: Sequence[Point], radius: float, y: float) -> Wire:
    def g(p: Point):
        return (p[0], y, p[1])

    edges: list[Edge] = []
    for s in segments(points, radius):
        if s[0] == "line":
            edges.append(Line(g(s[1]), g(s[2])))
        else:
            edges.append(ThreePointArc(g(s[1]), g(s[2]), g(s[3])))
    return Wire(edges)


def _start_plane(points: Sequence[Point], y: float) -> Plane:
    d = _unit(points[0], points[1])
    return Plane(
        origin=(points[0][0], y, points[0][1]), x_dir=(0, 1, 0), z_dir=(d[0], 0, d[1])
    )


def _swept(profile: Face, points: Sequence[Point], radius: float, y: float) -> Part:
    return sweep(
        profile,
        path=_wire(points, radius, y),
        transition=Transition.ROUND,
        is_frenet=False,
    )


def tube(points: Sequence[Point], radius: float, bend: float, y: float) -> Part:
    """A round wire or cable of `radius` along the path, its axis at `y`."""
    return _swept(_start_plane(points, y) * Circle(radius), points, bend, y)


def groove(
    points: Sequence[Point], radius: float, bend: float, past: float = 0.5
) -> Part:
    """A U-groove in the left half's seam face, open at y = 0, its round
    bottom of `radius` toward +y, lengthened by `past` at both ends so it
    runs into the pocket or bay at each."""
    pts = _extend(points, past)
    pl = _start_plane(pts, radius)
    # Local x is the gun's +y: the round bottom about the centre, and a box
    # from it up to the seam.
    u = Circle(radius) + Pos(-radius / 2 - 0.005, 0) * Rectangle(
        radius + 0.01, 2 * radius
    )
    return _swept(pl * u, pts, bend, radius)


def stroke(points: Sequence[Point], half_width: float, y0: float, y1: float) -> Part:
    """A line cut into the outer side, `2 * half_width` wide, from y0 to y1."""
    mid = (y0 + y1) / 2
    pl = _start_plane(points, mid)
    return _swept(pl * Rectangle(y1 - y0, 2 * half_width), points, 0.6, mid)
