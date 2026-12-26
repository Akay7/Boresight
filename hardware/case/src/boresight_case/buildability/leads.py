"""Whether leads reach when they are connected, fit where they are laid,
and pass every opening together."""

from __future__ import annotations

import math

import manifold3d as m3
import numpy as np

from boresight_case.buildability.motion import hits
from boresight_case.buildability.plan import (
    Finding,
    Join,
    Lay,
    State,
    Subject,
    Vec,
    walk,
)
from boresight_case.buildability.registry import Case, check
from boresight_case.mesh import intersection_volume

# The smallest circle round n equal wires side by side, in wire radii
# (packing of equal circles in a circle).
BUNDLE = {
    1: 1.0,
    2: 2.0,
    3: 1 + 2 / math.sqrt(3),
    4: 1 + math.sqrt(2),
    5: 2.702,
    6: 3.0,
    7: 3.0,
}
# Each end of a lead turns once: a quarter turn at twice its own diameter
# is what it needs beyond the straight line.
BEND = 2.0
RIBBON_END = 4.0  # estimate: how far a ribbon goes into a connector


def bundle_radius(wires: int, diameter: float) -> float:
    return BUNDLE[wires] * diameter / 2


def _at(state: State, subject: Subject, name: str, end: int) -> np.ndarray:
    """Where a lead's end is now, with its group held as it is."""
    lead = subject.leads[name]
    group = state.group.get(lead.parts[end], "")
    return np.asarray(lead.ends[end]) + np.asarray(
        state.offset.get(group, (0.0, 0.0, 0.0))
    )


@check("lead length")
def lead_length(case: Case) -> list[Finding]:
    """Each lead is long enough at the moment its second end is joined, and
    for its way through the finished gun."""
    out = []
    subject = case.subject
    for name, lead in subject.leads.items():
        if lead.length < lead.path:
            detail = (
                f"is {lead.length:.0f} mm and its way through the gun is "
                f"{lead.path:.0f} mm"
            )
            out.append(Finding("lead length", (name,), detail))
    for plan in case.plans:
        for n, action, state in walk(plan, subject):
            if not isinstance(action, Join) or action.lead not in subject.leads:
                continue
            if (action.lead, 1 - action.end) not in state.joined:
                continue  # its other end is free
            lead = subject.leads[action.lead]
            straight = float(
                np.linalg.norm(
                    _at(state, subject, action.lead, 0)
                    - _at(state, subject, action.lead, 1)
                )
            )
            if lead.flat:
                # A ribbon runs square to its connectors and turns at folds:
                # it needs the three sides of the box between them, and
                # what goes into each connector.
                a, b = (_at(state, subject, action.lead, e) for e in (0, 1))
                need = float(np.abs(a - b).sum()) + 2 * RIBBON_END
            else:
                turn = lead.diameter * BEND
                need = straight + 2 * (math.pi / 2 - 1) * turn
            if lead.length < need:
                out.append(
                    Finding(
                        "lead length",
                        (action.lead,),
                        f"is {lead.length:.0f} mm and needs at least {need:.0f} mm "
                        "when it is joined",
                        plan.name,
                        n,
                    )
                )
    return out


@check("stow")
def stow(case: Case) -> list[Finding]:
    """What a lead has over its straight line fits where it is to lie."""
    out = []
    subject = case.subject
    for name, lead in subject.leads.items():
        if not lead.stow:
            continue
        x0, x1, y0, y1, z0, z1 = lead.stow
        size = [x1 - x0, y1 - y0, z1 - z0]
        space = m3.Manifold.cube(size).translate([x0, y0, z0])
        full = sum(intersection_volume(space, m) for m in subject.parts.values())
        free = space.volume() - full
        extra = max(0.0, lead.length - math.dist(*lead.ends))
        r = bundle_radius(min(lead.wires, 7), lead.diameter)
        # Loose loops take about three times the wire's own volume.
        need = 3 * extra * math.pi * r**2
        if need > free:
            out.append(
                Finding(
                    "stow",
                    (name,),
                    f"has {extra:.0f} mm to spare, which needs {need / 1000:.1f} cm^3 "
                    f"where {free / 1000:.1f} are free",
                )
            )
    return out


@check("laying")
def laying(case: Case) -> list[Finding]:
    """Each lead laid from an open side reaches its groove."""
    out = []
    subject = case.subject
    for plan in case.plans:
        for n, action, state in walk(plan, subject):
            if not (isinstance(action, Lay) and action.out):
                continue
            for name in action.leads:
                mesh = subject.lead_meshes.get(name)
                if mesh is None:
                    continue
                own = subject.leads[name].parts if name in subject.leads else ()
                obstacles = {
                    p: (subject.parts[p], subject.limit(name, p))
                    for p in state.members(action.into)
                    if p not in own
                }
                for other, (v, near, far) in hits(mesh, action.out, obstacles).items():
                    out.append(
                        Finding(
                            "laying",
                            (name, other),
                            f"runs into it by {v:.1f} mm^3, {near:.0f} to {far:.0f} mm "
                            "from its groove",
                            plan.name,
                            n,
                        )
                    )
    return out


def _between(path: tuple[Vec, ...], step: float = 0.25) -> list[Vec]:
    out = [path[0]]
    for a, b in zip(path, path[1:], strict=False):
        n = max(1, math.ceil(math.dist(a, b) / step))
        out += [
            tuple(p + (q - p) * k / n for p, q in zip(a, b, strict=True))
            for k in range(1, n + 1)
        ]
    return out


@check("wires")
def wires(case: Case) -> list[Finding]:
    """Wires that share a way pass it together, side by side: a ball as
    wide as their bundle rolls along it."""
    out = []
    for way in case.subject.passages:
        r = bundle_radius(way.wires, way.diameter)
        ball = m3.Manifold.sphere(r, 40)
        worst, where = 0.0, ""
        for at in _between(way.path):
            here = ball.translate(list(at))
            for p in way.through:
                v = intersection_volume(here, case.subject.parts[p])
                if v > worst:
                    worst, where = v, p
        if worst > 0.05:
            count = f"{way.wires} wires" if way.wires > 1 else "a wire"
            out.append(
                Finding(
                    "wires",
                    (way.name, where),
                    f"{count} of {way.diameter:g} mm need {2 * r:.2f} mm and are "
                    f"pinched by {worst:.2f} mm^3",
                )
            )
    return out
