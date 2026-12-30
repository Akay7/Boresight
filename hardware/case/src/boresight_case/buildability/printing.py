"""Whether a part prints as it lies: layer by layer, what each new layer
lays over air, and what holds it.

A bridge is held at both ends of a straight line of filament. Plastic
held on one side only is a ledge, and gets a much smaller limit. The
older overhang check (`checks.analyse_overhangs`) looks at slopes; it
takes any narrow flat underside for a bridge.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from functools import lru_cache

import manifold3d as m3
import numpy as np

from boresight_case.buildability.plan import Finding
from boresight_case.buildability.registry import Case, check
from boresight_case.geom import MAX_BRIDGE

LAYER = 0.2
NOZZLE = 0.4
MAX_LEDGE = 1.5  # a short overhang off a wall, as the small gun's spec has it
SLOPE = 0.05  # a layer may reach this far past 45 degrees
MIN_SKIN = 3  # layers: a floor or a roof of fewer has holes, or tears
_ROUND = m3.JoinType.Round


def _spans(section: m3.CrossSection, y: float) -> list[tuple[float, float]]:
    """Where the line at `y` is inside a section, as (from, to) in x."""
    xs = []
    for poly in section.to_polygons():
        p = np.asarray(poly)
        q = np.roll(p, -1, axis=0)
        cross = (p[:, 1] <= y) != (q[:, 1] <= y)
        a, b = p[cross], q[cross]
        xs += list(a[:, 0] + (y - a[:, 1]) * (b[:, 0] - a[:, 0]) / (b[:, 1] - a[:, 1]))
    xs.sort()
    return list(zip(xs[::2], xs[1::2], strict=False))


def _bridged(
    piece: m3.CrossSection, below: m3.CrossSection, turn: float, pitch: float
) -> m3.CrossSection:
    """The part of `piece` that lines laid at `turn` degrees carry, each
    held at both ends and no longer than a bridge may be."""
    p, b = piece.rotate(-turn), below.rotate(-turn)
    _, y0, _, y1 = p.bounds()
    # Lines that share the piece's whole width out between them.
    pitch = (y1 - y0) / max(1, round((y1 - y0) / pitch))
    strips = []
    for y in np.arange(y0 + pitch / 2, y1, pitch):
        held = _spans(b, y)
        for x0, x1 in _spans(p, y):
            if x1 - x0 <= MAX_BRIDGE + 0.05 and all(
                any(h0 - 0.02 <= x <= h1 + 0.02 for h0, h1 in held)
                for x in (x0 - 0.08, x1 + 0.08)
            ):
                strips.append(
                    m3.CrossSection.square([x1 - x0, pitch + 0.02]).translate(
                        [x0, y - pitch / 2 - 0.01]
                    )
                )
    if not strips:
        return m3.CrossSection()
    return m3.CrossSection.batch_boolean(strips, m3.OpType.Add).rotate(turn)


def hanging(
    layer: m3.CrossSection, below: m3.CrossSection
) -> Iterator[tuple[m3.CrossSection, float]]:
    """The pieces of a layer that nothing holds, with how far each reaches
    from what is under it."""
    near = below.offset(MAX_LEDGE, _ROUND)
    if (layer - near).area() < 0.05:
        return
    over_air = layer - below.offset(LAYER + SLOPE, _ROUND)
    for piece in over_air.decompose():
        if (piece - near).area() < 0.05:
            continue
        grown = piece.offset(LAYER + SLOPE + 0.1, _ROUND)
        whole = layer ^ grown
        loose = piece
        for turn in range(0, 180, 15):
            loose = loose - _bridged(whole - below, below, turn, 0.4)
            if (loose - near).area() < 0.05:
                break
        left = [c for c in (loose - near).decompose() if c.area() > 0.05]
        if not left:
            continue
        reach = MAX_LEDGE
        while (
            reach < 60
            and sum((c - below.offset(reach + 0.5, _ROUND)).area() for c in left) > 0.02
        ):
            reach += 0.5
        yield loose, reach + 0.5


def thin(layer: m3.CrossSection) -> list[m3.CrossSection]:
    """The pieces of a layer too narrow for the nozzle to lay."""
    opened = layer.offset(-NOZZLE / 2 + 0.01, _ROUND).offset(NOZZLE / 2 + 0.03, _ROUND)
    return [c for c in (layer - opened).decompose() if c.area() > 0.25]


def skin(layers: Sequence[m3.CrossSection]) -> list[m3.CrossSection]:
    """Where plastic that starts in the second of these layers is gone by
    the last: a floor or a roof too thin to hold. The edge of a slope does
    not count: it is no wider than the layers are high."""
    before, first, *rest = layers
    starts = first - before
    lasts = starts
    for layer in rest:
        lasts = lasts ^ layer
    wide = 0.5 * LAYER * len(rest) + NOZZLE
    opened = (starts - lasts).offset(-wide, _ROUND).offset(wide, _ROUND)
    return [c for c in opened.decompose() if c.area() > 1.0]


@lru_cache(maxsize=256)
def _inspect(key: int, part: m3.Manifold) -> tuple[tuple[float, ...], ...]:
    """(kind, height, size, x, y) of each fault, one for each run of
    layers: kind 0 hangs, 1 is thin, 2 is a skin."""
    z0, z1 = part.bounding_box()[2], part.bounding_box()[5]
    heights = [float(z) for z in np.arange(z0 + LAYER / 2, z1 - 0.01, LAYER)]
    layers = [part.slice(z) for z in heights]
    out: list[tuple[float, ...]] = []
    last = [-9.0, -9.0, -9.0]

    def found(kind: int, z: float, size: float, piece: m3.CrossSection) -> None:
        if z - last[kind] > 1.0:
            x0, y0, x1, y1 = piece.bounds()
            out.append((kind, z - z0, size, (x0 + x1) / 2, (y0 + y1) / 2))
        last[kind] = z

    none = m3.CrossSection()
    padded = [none, *layers, *[none] * MIN_SKIN]
    for i, (z, layer) in enumerate(zip(heights, layers, strict=True)):
        for piece in skin(padded[i : i + 1 + MIN_SKIN]):
            found(2, z, 0.0, piece)
        if i == 0:
            continue
        for piece, reach in hanging(layer, layers[i - 1]):
            found(0, z, reach, piece)
        narrow = thin(layer)
        if narrow:
            c = max(narrow, key=lambda s: s.area())
            x0, y0, x1, y1 = c.bounds()
            found(1, z, c.area() / max(x1 - x0, y1 - y0, 0.01), c)
    return tuple(out)


def _described(kind: float, height: float, size: float, x: float, y: float) -> str:
    where = f"{height:.1f} mm up, at ({x:.0f}, {y:.0f}) as it lies"
    if kind == 0:
        return f"hangs {size:.1f} mm over air, held on one side at most, {where}"
    if kind == 2:
        return f"is a floor or a roof of fewer than {MIN_SKIN} layers, {where}"
    return f"is only about {max(size, 0.01):.2f} mm thick, {where}"


def faults(part: m3.Manifold) -> list[str]:
    """What stops one part, as it lies on the bed, from printing alone."""
    return [_described(*f) for f in _inspect(id(part), part)]


@check("printing")
def printing(case: Case) -> list[Finding]:
    """Every printed part prints as it is exported, with no support."""
    out = []
    for name, part in case.subject.printed.items():
        found = _inspect(id(part), part)
        # One finding for each kind: the worst, and how many places.
        for kind, worst in ((0, max), (1, min), (2, max)):
            places = [f for f in found if f[0] == kind]
            if not places:
                continue
            f = worst(places, key=lambda t: t[2])
            more = f", and {len(places) - 1} more places" if len(places) > 1 else ""
            what = ("overhang", "thin", "skin")[kind]
            out.append(Finding("printing", (name, what), _described(*f) + more))
    return out
