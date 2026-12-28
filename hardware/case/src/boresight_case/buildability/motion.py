"""Whether each part can be moved to its place, past what is there already.

A part goes back along its way out from home, a millimetre at a time. It
may overlap another part by no more than the plan's contacts allow, at
home as on the way: no pair is excused outright.
"""

from __future__ import annotations

import math
from collections.abc import Iterator, Mapping, Sequence

import manifold3d as m3
import numpy as np

from boresight_case.buildability.plan import (
    GUN,
    Finding,
    Loose,
    Place,
    State,
    Subject,
    Take,
    Vec,
    complete,
    moving,
    walk,
)
from boresight_case.buildability.registry import Case, check
from boresight_case.checks import INTERFERENCE_TOLERANCE
from boresight_case.mesh import intersection_volume

STEP = 1.0  # mm between the places looked at along a path


def positions(out: Sequence[Vec], step: float = STEP) -> Iterator[tuple[float, Vec]]:
    """(distance from home, displacement) along a way out, home left out."""
    at = np.zeros(3)
    gone = 0.0
    for leg in out:
        leg = np.asarray(leg, float)
        length = float(np.linalg.norm(leg))
        n = max(1, math.ceil(length / step))
        for k in range(1, n + 1):
            yield gone + length * k / n, tuple(at + leg * k / n)
        at = at + leg
        gone += length


def _box(m: m3.Manifold) -> np.ndarray:
    return np.array(m.bounding_box())


def _touch(a: np.ndarray, b: np.ndarray) -> bool:
    return bool(np.all(a[:3] <= b[3:]) and np.all(b[:3] <= a[3:]))


def hits(
    part: m3.Manifold,
    out: Sequence[Vec],
    obstacles: Mapping[str, tuple[m3.Manifold, float]],
) -> dict[str, tuple[float, float, float]]:
    """What `part` runs into along its way out, home included: for each
    obstacle, its worst overlap and the nearest and farthest distance from
    home where it is over its limit. Obstacles come with their limits."""
    found: dict[str, tuple[float, float, float]] = {}
    pbox = _box(part)
    boxes = {n: _box(m) for n, (m, _) in obstacles.items()}
    places = [(0.0, (0.0, 0.0, 0.0)), *positions(out)]
    for dist, by in places:
        moved_box = pbox + np.array([*by, *by])
        near = [n for n in obstacles if _touch(moved_box, boxes[n])]
        if not near:
            continue
        moved = part.translate(list(by))
        for n in near:
            other, limit = obstacles[n]
            v = intersection_volume(moved, other)
            if v > max(limit, INTERFERENCE_TOLERANCE):
                worst, first, last = found.get(n, (0.0, dist, dist))
                found[n] = (max(worst, v), min(first, dist), max(last, dist))
    return found


def _obstacles(
    subject: Subject, state: State, action: Place, name: str, going: set[str]
) -> dict[str, tuple[m3.Manifold, float]]:
    into = action.into if isinstance(action, Place | Loose) else GUN
    return {
        p: (standing(subject, state, p), subject.limit(name, p))
        for p in state.members(into)
        if p not in going
    }


PINCH = 0.5  # mm^3: a wire's model is stiff, a wire gives a little


def _wires(
    subject: Subject, state: State, into: str, name: str
) -> dict[str, tuple[m3.Manifold, float]]:
    """The wires that lie in the gun already, for a part to come down on."""
    return {
        f"the {lead} wire": (mesh, max(PINCH, subject.limit(name, lead)))
        for lead, mesh in subject.lead_meshes.items()
        if state.laid.get(lead) == into and name not in subject.leads[lead].parts
    }


def standing(subject: Subject, state: State, name: str) -> m3.Manifold:
    """A fitted part as it is now: at home, unless it is still loose, and
    a socket without its plug until a lead is joined to it."""
    mesh = subject.parts[name]
    if name in subject.sockets and not state.plugged(name, subject.leads):
        mesh = subject.bare[name]
    return mesh.translate(list(state.loose[name])) if name in state.loose else mesh


def _shape(subject: Subject, name: str) -> m3.Manifold:
    return subject.bare.get(name, subject.parts[name])


@check("complete")
def everything_once(case: Case) -> list[Finding]:
    """Every part, lead and end is used once, by the plan."""
    return [f for plan in case.plans for f in complete(plan, case.subject)]


@check("room")
def room(case: Case) -> list[Finding]:
    """The spaces the gun must keep clear, for solder and the like, are."""
    return [
        Finding("room", (name, part), f"takes {v:.1f} mm^3 of the space it needs")
        for name, space in case.subject.rooms.items()
        for part, mesh in case.subject.parts.items()
        if (v := intersection_volume(space, mesh)) > 0.05
    ]


@check("held")
def held(case: Case) -> list[Finding]:
    """What the finished gun must hold does not slide or drop."""
    out = []
    parts = case.subject.parts
    for h in case.subject.held:
        mesh = h.mesh if h.mesh is not None else parts[h.part]
        others = [m for n, m in parts.items() if n != h.part]
        rest = sum(intersection_volume(mesh, m) for m in others)
        for by in h.by:
            moved = mesh.translate(list(by))
            if sum(intersection_volume(moved, m) for m in others) < rest + 0.2:
                far = float(np.linalg.norm(by))
                along = ", ".join(f"{v:.1f}" for v in by)
                detail = f"moves {far:.1f} mm freely, along ({along})"
                out.append(Finding("held", (h.name,), detail))
                break
    return out


@check("pads")
def pads(case: Case) -> list[Finding]:
    """Every pin that is soldered to a board comes out at the board."""
    out = []
    for pad in case.subject.pads:
        box = _box(case.subject.parts[pad.board])
        at = np.asarray(pad.at)
        off = float(
            np.linalg.norm(np.maximum(0, np.maximum(box[:3] - at, at - box[3:])))
        )
        if off > 0.3:
            detail = f"its pin is {off:.1f} mm off the board"
            out.append(Finding("pads", (pad.part, pad.board), detail))
    return out


@check("motion")
def motion(case: Case) -> list[Finding]:
    """Every part reaches its place."""
    out = []
    subject = case.subject
    for plan in case.plans:
        for n, action, state in walk(plan, subject):
            if not isinstance(action, Place | Loose | Take):
                continue
            match action:
                case Place():
                    going = moving(action, state)
                case Loose():
                    going = (action.part,)
                case Take():
                    going = action.what
            for name in going:
                if name not in subject.parts:
                    continue  # `complete` says so
                obstacles = _obstacles(subject, state, action, name, set(going))
                if isinstance(action, Place):
                    obstacles |= _wires(subject, state, action.into, name)
                part = _shape(subject, name)
                if isinstance(action, Loose):
                    part = part.translate(list(action.at))
                for other, (v, near, far) in hits(part, action.out, obstacles).items():
                    where = (
                        "where it sits"
                        if far == 0
                        else f"from {near:.0f} to {far:.0f} mm from home"
                    )
                    out.append(
                        Finding(
                            "motion",
                            (name, other),
                            f"runs into it by up to {v:.1f} mm^3, {where}",
                            plan.name,
                            n,
                        )
                    )
    return out


@check("clips")
def clips(case: Case) -> list[Finding]:
    """A part held by clips does not come back out the way it went in."""
    out = []
    subject = case.subject
    for plan in case.plans:
        for n, action, state in walk(plan, subject):
            if not (isinstance(action, Place) and action.clips and action.out):
                continue
            leg = np.asarray(action.out[0], float)
            back = leg / np.linalg.norm(leg)
            for name in moving(action, state):
                part = subject.parts[name]
                held = any(
                    intersection_volume(part.translate(list(back)), other)
                    > intersection_volume(part, other) + 0.3
                    for other, _ in _obstacles(
                        subject, state, action, name, {name}
                    ).values()
                )
                if not held:
                    out.append(
                        Finding(
                            "clips", (name,), "its clips catch on nothing", plan.name, n
                        )
                    )
    return out


# -- closed openings -------------------------------------------------------------------


def _facing(direction: Vec) -> list[float]:
    """The rotation (degrees about x, then y, then z) that turns
    `direction` to +z, for slicing across it."""
    d = np.asarray(direction, float)
    d = d / np.linalg.norm(d)
    # First about x, to take y away; then about y, to take x away.
    about_x = math.degrees(math.atan2(d[1], d[2]))
    rest = math.hypot(d[1], d[2])
    about_y = -math.degrees(math.atan2(d[0], rest))
    return [about_x, about_y, 0.0]


def _hole_round(
    slab: m3.CrossSection, inside: m3.CrossSection
) -> m3.CrossSection | None:
    """The closed opening of `slab` that holds all of `inside`, if any."""
    whole = m3.CrossSection(
        [p for p in slab.to_polygons() if _signed(p) > 0], m3.FillRule.Positive
    )
    for hole in (whole - slab).decompose():
        if (inside - hole.offset(0.05, m3.JoinType.Miter)).area() < 0.05:
            return hole
    return None


def _signed(poly) -> float:
    p = np.asarray(poly)
    q = np.roll(p, 1, axis=0)
    return 0.5 * float(np.dot(q[:, 0], p[:, 1]) - np.dot(q[:, 1], p[:, 0]))


def _fits(size: Sequence[float], hole: m3.CrossSection) -> bool:
    """Whether a box of `size` can pass a hole end first, on its two
    smallest sides."""
    x0, y0, x1, y1 = hole.bounds()
    room = sorted((x1 - x0, y1 - y0))
    small = sorted(size)[:2]
    return small[0] <= room[0] + 0.05 and small[1] <= room[1] + 0.05


@check("openings")
def openings(case: Case) -> list[Finding]:
    """A part that goes through a closed opening carries only leads whose
    other end goes through it too, or is already there on its own side."""
    out = []
    subject = case.subject
    for plan in case.plans:
        for n, action, state in walk(plan, subject):
            if not (isinstance(action, Place) and action.out):
                continue
            going = set(moving(action, state)) & set(subject.parts)
            carried = list(state.leads_of(going, subject.leads))
            if not carried:
                continue
            turn = _facing(action.out[0])
            far = sum(float(np.linalg.norm(leg)) for leg in action.out[:1])
            parts = {
                p: subject.parts[p].rotate(turn)
                for p in state.members(action.into)
                if p not in going
            }
            for name in sorted(going):
                here = [c for c in carried if name in subject.leads[c[0]].parts]
                if not here:
                    continue
                shape = _shape(subject, name).rotate(turn)
                z0, z1 = _box(shape)[[2, 5]]
                cut = shape.slice((z0 + z1) / 2)
                for other, mesh in parts.items():
                    o0, o1 = _box(mesh)[[2, 5]]
                    for level in np.arange(max(o0, z0) + 0.3, min(o1, z1 + far), 1.0):
                        hole = _hole_round(mesh.slice(float(level)), cut)
                        if hole is None:
                            continue
                        for lead_name, end in here:
                            bad = _left_behind(
                                subject, state, lead_name, end, going, turn, level, hole
                            )
                            if bad:
                                out.append(
                                    Finding(
                                        "openings",
                                        (name, lead_name, other),
                                        f"goes through a closed opening, but its "
                                        f"lead's other end, on {bad}, does not fit",
                                        plan.name,
                                        n,
                                    )
                                )
                        here = [
                            c for c in here if not any(c[0] in f.parts for f in out)
                        ]
    return out


def _left_behind(
    subject: Subject,
    state: State,
    lead_name: str,
    end: int,
    going: set[str],
    turn: list[float],
    level: float,
    hole: m3.CrossSection,
) -> str:
    """What is on the lead's other end, if it is on the far side of the
    opening at `level` and cannot come through it."""
    lead = subject.leads[lead_name]
    what = lead.parts[end]
    if (lead_name, end) not in state.joined:
        return "" if _fits(lead.plug[end], hole) else f"its own end at {what}"
    if what in going or what not in subject.parts:
        return ""
    other = _box(subject.parts[what].rotate(turn))
    if other[2] >= level - 0.3:
        # All of it is on the side the part comes from, but for the round of a
        # wire or a cable that just reaches this level.
        return ""
    return "" if _fits(other[3:] - other[:3], hole) else what
