"""Whether hands and tools reach each joint, with the gun as it is then.

Each tool is a simple solid, pointing back along the way it comes from.
Sizes marked "guess" are ordinary hands and tools, not measured ones.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import manifold3d as m3
import numpy as np

from boresight_case.buildability.motion import _box, _facing, _touch, standing
from boresight_case.buildability.plan import (
    GUN,
    Drive,
    Finding,
    Join,
    State,
    Subject,
    Touch,
    Vec,
    walk,
)
from boresight_case.buildability.registry import Case, check
from boresight_case.mesh import intersection_volume

LONG = 90.0  # how far out from the joint a tool must be clear


def _rod(*sections: tuple[float, float, float]) -> m3.Manifold:
    """A tool along +z from the joint: (from, to, diameter) pieces."""
    out = m3.Manifold()
    for z0, z1, d in sections:
        out = out + m3.Manifold.cylinder(z1 - z0, d / 2, d / 2, 24).translate(
            [0, 0, z0]
        )
    return out


def _bar(z0: float, z1: float, wide: float, thick: float) -> m3.Manifold:
    return m3.Manifold.cube([wide, thick, z1 - z0], True).translate(
        [0, 0, (z0 + z1) / 2]
    )


@dataclass(frozen=True)
class Tool:
    source: str
    build: Callable[[], m3.Manifold]
    # Turns it may be held at, about its own axis.
    turns: tuple[float, ...] = (0.0,)


TOOLS = {
    "iron": Tool(
        "guess: a 2 mm chisel tip, 4 mm barrel after 15 mm, 9 mm after 45",
        lambda: _rod((0.6, 15, 2.0), (15, 45, 4.5), (45, LONG, 9.0)),
    ),
    "probe": Tool(
        "guess: a meter probe, 2 mm tip, 6 mm after 15 mm",
        lambda: _rod((0.3, 15, 2.0), (15, LONG, 6.0)),
    ),
    "hex key 2.5": Tool(
        "datasheet: ISO 2936 2.5 mm key, 2.9 mm across corners, long arm out",
        lambda: _rod((0.2, 58, 2.9)),
    ),
    "hex key 2": Tool(
        "datasheet: ISO 2936 2 mm key, 2.3 mm across corners, long arm out",
        lambda: _rod((0.2, 52, 2.3)),
    ),
    "wrench 5.5": Tool(
        "guess: a 5.5 mm nut spinner, 8.5 mm across",
        lambda: _rod((0.2, LONG, 8.5)),
    ),
    "fingers": Tool(
        "guess: two fingertips on a plug, 24 x 12 mm, from 3 mm out",
        lambda: _bar(3.0, LONG, 24.0, 12.0),
        (0.0, 90.0),
    ),
    "fingertip": Tool(
        "guess: one fingertip on a button, 16 mm across, a cone from 8",
        lambda: (
            m3.Manifold.cylinder(8.0, 4.0, 8.0, 24).translate([0, 0, 0.1])
            + _rod((8.0, LONG, 16.0))
        ),
    ),
    "serial adapter": Tool(
        "guess: a 6-pin USB-serial board, 18 x 4 mm, its 6 mm pins 3.5 mm in",
        lambda: (
            _bar(0.1, 2.5, 13.4, 0.7)
            + _bar(2.55, 5.1, 15.3, 2.6)
            + _bar(5.1, 45.0, 18.0, 4.0)
        ),
    ),
    "tweezers": Tool(
        "guess: flat tweezers holding a plug, 10 x 4 mm",
        lambda: _bar(3.0, LONG, 10.0, 4.0),
        (0.0, 45.0, 90.0, 135.0),
    ),
    "usb-c plug": Tool(
        "datasheet: USB-C cable assembly, shell 8.25 x 2.4 x 6.65 mm, "
        "overmold up to 12.35 x 6.5 mm",
        lambda: _bar(-6.5, 0.05, 8.25, 2.4) + _bar(0.05, LONG / 2, 12.35, 6.5),
        (0.0, 90.0),
    ),
}


def tool_at(tool: str, at: Vec, way: Vec, turn: float = 0.0) -> m3.Manifold:
    """The tool with its tip at `at`, coming from `way`."""
    return placed(TOOLS[tool].build().rotate([0, 0, turn]), at, way)


def placed(body: m3.Manifold, at: Vec, way: Vec) -> m3.Manifold:
    """A solid drawn along +z, with its foot at `at` and pointing `way`."""
    about_x, about_y, _ = _facing(way)
    # `_facing` turns `way` to +z; the solid goes the other way round.
    return body.rotate([0, -about_y, 0]).rotate([-about_x, 0, 0]).translate(list(at))


def blocked(
    subject: Subject,
    state: State,
    group: str,
    tool: str,
    at: Vec,
    ways: tuple[Vec, ...],
    on: tuple[str, ...],
    slack: float = 0.5,
) -> dict[str, float] | None:
    """None if the tool reaches `at` from one of `ways`; otherwise what is
    in the way of the best of them."""
    best: dict[str, float] | None = None
    parts = {
        p: standing(subject, state, p) for p in state.members(group) if p not in on
    }
    for way in ways:
        for turn in TOOLS[tool].turns:
            body = tool_at(tool, at, way, turn)
            box = _box(body)
            inside = {
                p: v
                for p, m in parts.items()
                if _touch(box, _box(m)) and (v := intersection_volume(body, m)) > slack
            }
            if not inside:
                return None
            if best is None or sum(inside.values()) < sum(best.values()):
                best = inside
    return best


def _report(tool: str, blocking: dict[str, float]) -> str:
    worst = sorted(blocking, key=blocking.get, reverse=True)[:3]
    return f"no way in for the {tool}: {', '.join(worst)} in the way"


@check("reach")
def reach(case: Case) -> list[Finding]:
    """Every joint, screw and test point can be got at when it is made."""
    out = []
    subject = case.subject
    for plan in case.plans:
        for n, action, state in walk(plan, subject):
            found: list[tuple[tuple[str, ...], str]] = []
            match action:
                case Join() if action.ways:
                    lead = subject.leads[action.lead]
                    on = lead.parts[action.end]
                    group = state.group.get(on, GUN)
                    bad = blocked(
                        subject,
                        state,
                        group,
                        action.tool,
                        lead.ends[action.end],
                        action.ways,
                        (on,),
                    )
                    if bad:
                        found.append(((action.lead, on), _report(action.tool, bad)))
                case Touch():
                    bad = blocked(
                        subject,
                        state,
                        GUN,
                        action.tool,
                        action.at,
                        action.ways,
                        action.on,
                    )
                    if bad:
                        found.append(((action.what,), _report(action.tool, bad)))
                case Drive():
                    tools = [(action.screw, action.tool, action.way)]
                    if action.nut_tool:
                        tools.append((action.also[-1], action.nut_tool, action.nut_way))
                    for part, tool, way in tools:
                        at = _end(subject.parts[part], way)
                        own = (action.screw, *action.also)
                        bad = blocked(subject, state, GUN, tool, at, (way,), own)
                        if bad:
                            found.append(((part,), _report(tool, bad)))
            out += [Finding("reach", p, d, plan.name, n) for p, d in found]
    return out


def _end(part: m3.Manifold, way: Vec) -> Vec:
    """The middle of a part's face toward `way`."""
    box = _box(part)
    centre = (box[:3] + box[3:]) / 2
    w = np.asarray(way, float)
    half = (box[3:] - box[:3]) / 2
    return tuple(centre + w * float(np.abs(half @ np.abs(w))) / float(w @ w))
