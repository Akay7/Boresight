"""Printed caps for the small gun's Cherry MX switches, in place of bought
keycaps: a trigger blade, and a button for the two side switches.

Both are drawn in the switch's own frame (`vendor._mx`): x along the stem from
the plate's face, y toward the switch's pins (up in the gun), z across. Each
has a boss that goes down into the switch round its stem, with a slot for the
stem's cross. Neither has a skirt round the housing, so they can be smaller
than a keycap.
"""

from __future__ import annotations

from build123d import (
    Axis,
    Edge,
    Face,
    Location,
    Part,
    Plane,
    Rectangle,
    RectangleRounded,
    Wire,
    chamfer,
    extrude,
)

from boresight_case.config import Printer
from boresight_case.geom import box, union
from boresight_case.small import layout as L
from boresight_case.vendor import MX_ABOVE, MX_STEM_TOP, MX_TRAVEL

TRIGGER, SIDE_BUTTON = "small-trigger-mx", "small-side-button-mx"
COUNT = {TRIGGER: 1, SIDE_BUTTON: 2}

# The switch: the stem's cross is 4.0 to 4.1 mm each way and 3.6 mm long, its
# arm across 1.25 to 1.3 mm thick and its arm up 1.05 to 1.15. The hole round it
# takes a boss of at most 5.5 (up) by 7.2 mm (across), and a box switch, with a
# wall round its cross, one of 6 by 6. From the Deskthority wiki and the KeyV2
# keycap library.
CROSS_LEN = 3.6
# The slots' length, and the arms they take: each slot is wider than its arm by
# the printer's stem clearance on each side, as a printed slot closes. The arm
# up has 0.05 mm more: its slot has a roof over air when the trigger prints.
SLOT = 4.4  # at most: a tight slot is shorter, or its roof hangs too far
ARM_ACROSS, ARM_UP = 1.3, 1.2
LEAD_IN = 0.25  # the slots' mouth is wider by this on each side
BOSS = (5.2, 5.6)  # up, across: into either kind of switch, and a print grows
BOSS_X = MX_STEM_TOP - CROSS_LEN  # its end rests on the stem's shoulder
SLOT_END = MX_STEM_TOP + 0.4
# The body's underside stays this far off the housing when it is pressed.
OVER_HOUSING = 0.5
BODY_X = MX_ABOVE + MX_TRAVEL + OVER_HOUSING

# The side button: narrower up than across, which shows how it goes on.
BUTTON = (14.0, 16.0)  # up, across: along the gun
BUTTON_TOP = 17.4
BUTTON_ROUND = 3.5
BUTTON_EDGE = 1.2

# The trigger's side view: (x, y) from the switch's axis. The front is hollow
# for the finger, and the tip curls forward.
BLADE_FRONT = [
    (18.6, 9.2),
    ("Q", (17.0, 5.0), (16.7, 0.5)),
    ("Q", (16.7, -6.0), (21.4, -10.6)),
]
BLADE_BACK = [
    ("Q", (22.0, -12.0), (20.4, -12.3)),
    ("Q", (12.4, -10.6), (BODY_X, -3.6)),
    ("L", (BODY_X, 9.2)),
]
BLADE_W = BOSS[1]  # as wide as its boss, so both lie on the bed
BLADE_EDGE = 0.8
BLADE_ROUND = 1.2  # every corner of the side view


def with_stem(body: Part, clearance: float, edge: float = 0.5) -> Part:
    """The body with its boss, slotted for the stem's cross."""
    slot_across, slot_up = ARM_ACROSS + 2 * clearance, ARM_UP + 2 * clearance
    up, across = BOSS[0] / 2, BOSS[1] / 2
    boss = box(BOSS_X, BODY_X + 1.5, -up, up, -across, across)
    boss = chamfer(boss.edges().filter_by(Axis.X), edge)
    length = min(SLOT, SLOT - 0.1 + 2 * clearance)
    s = length / 2
    # The slot across runs out of both sides of the boss, below the body: its
    # two halves give a little, and no thin wall is left at the slot's ends.
    slot = union(
        [
            box(BOSS_X - 1, SLOT_END, -slot_across / 2, slot_across / 2, -s, s),
            box(BOSS_X - 1, BODY_X, -slot_across / 2, slot_across / 2, -across, across),
            box(BOSS_X - 1, SLOT_END, -s, s, -slot_up / 2, slot_up / 2),
            _mouth(slot_across, 2 * across) & box(0, 30, -s, s, -across, across),
            _mouth(length, slot_up) & box(0, 30, -s, s, -across, across),
        ]
    )
    return body + boss - slot


def _mouth(up: float, across: float) -> Part:
    """A slot's bevelled way in, at the boss's end."""
    end = Plane(origin=(BOSS_X, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0))
    wide = Rectangle(up + 2 * LEAD_IN, across + 2 * LEAD_IN)
    return extrude(end * wide, LEAD_IN, taper=44.9)


def side_button(clearance: float = Printer.button_stem_clearance) -> Part:
    up, across = BUTTON
    face = Plane(origin=(BODY_X, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0))
    body = extrude(
        face * RectangleRounded(up, across, BUTTON_ROUND), BUTTON_TOP - BODY_X
    )
    body = chamfer(body.faces().sort_by(Axis.X)[-1].edges(), BUTTON_EDGE)
    under = body.faces().sort_by(Axis.X)[0].edges()
    return with_stem(chamfer(under, 0.5), clearance)


def _blade_side() -> Face:
    """The trigger's side view, every corner of it rounded."""
    from boresight_case.small.body import _round

    start = at = BLADE_FRONT[0]
    edges = []
    for kind, *points in [*BLADE_FRONT[1:], *BLADE_BACK]:
        make = Edge.make_line if kind == "L" else Edge.make_bezier
        edges.append(make(at, *points))
        at = points[-1]
    edges.append(Edge.make_line(at, start))
    return Face(_round(Wire(edges), BLADE_ROUND, BLADE_ROUND, True))


def trigger(clearance: float = Printer.trigger_stem_clearance) -> Part:
    body = extrude(_blade_side(), amount=BLADE_W / 2, both=True)
    ends = body.faces().sort_by(Axis.Z)
    body = chamfer([*ends[0].edges(), *ends[-1].edges()], BLADE_EDGE)
    return with_stem(body, clearance)


def shapes(printer: Printer | None = None) -> dict[str, Part]:
    """Each cap in its switch's frame."""
    p = printer or Printer()
    return {
        TRIGGER: trigger(p.trigger_stem_clearance),
        SIDE_BUTTON: side_button(p.button_stem_clearance),
    }


def oriented(name: str, shape: Part) -> Part:
    """As it prints, with no support: the trigger on its side, the button on
    its face with the boss up."""
    if name == SIDE_BUTTON:
        shape = Location((0, 0, 0), (0, 90, 0)) * shape
    bb = shape.bounding_box()
    centre = ((bb.min.X + bb.max.X) / 2, (bb.min.Y + bb.max.Y) / 2, bb.min.Z)
    return Location(tuple(-c for c in centre)) * shape


def placed(caps: dict[str, Part]) -> dict[str, tuple[Part, tuple[float, ...]]]:
    """Each cap where it sits in the gun, by the keycap it replaces, and the
    way it is pressed."""
    at = Plane(origin=(L.PLATE_X, 0, L.KEY_Z), x_dir=(1, 0, 0), z_dir=(0, -1, 0))
    out = {"keycap": (Location(at) * caps[TRIGGER], (-1.0, 0.0, 0.0))}
    for name, (x, z) in L.BUTTONS.items():
        at = Plane(origin=(x, L.SIDE_PLATE_Y, z), x_dir=(0, 1, 0), z_dir=(1, 0, 0))
        out[f"keycap {name}"] = (
            Location(at) * caps[SIDE_BUTTON],
            (0.0, -1.0, 0.0),
        )
    return out
