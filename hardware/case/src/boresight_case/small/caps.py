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
    RectangleRounded,
    Wire,
    chamfer,
    extrude,
)

from boresight_case.geom import box, union
from boresight_case.small import layout as L
from boresight_case.vendor import MX_ABOVE, MX_STEM_TOP, MX_TRAVEL

TRIGGER, SIDE_BUTTON = "small-trigger-mx", "small-side-button-mx"
COUNT = {TRIGGER: 1, SIDE_BUTTON: 2}

# The switch: the stem's cross is 4.0 to 4.1 mm each way and 3.6 mm long, its
# arm across 1.25 to 1.3 mm thick and its arm up 1.05 to 1.15. The hole round it
# takes a boss of at most 5.5 (up) by 7.2 mm (across). From the Deskthority wiki
# and the KeyV2 keycap library.
CROSS_LEN = 3.6
# The slots, drawn about 0.1 mm wide of the stem: a printed slot closes by that.
SLOT = 4.25
SLOT_ACROSS, SLOT_UP = 1.38, 1.25
BOSS = (5.3, 6.6)  # up, across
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


def _with_stem(body: Part, edge: float) -> Part:
    """The body with its boss, slotted for the stem's cross."""
    up, across = BOSS[0] / 2, BOSS[1] / 2
    boss = box(BOSS_X, BODY_X + 1.5, -up, up, -across, across)
    boss = chamfer(boss.edges().filter_by(Axis.X), edge)
    s = SLOT / 2
    slot = union(
        [
            box(BOSS_X - 1, SLOT_END, -SLOT_ACROSS / 2, SLOT_ACROSS / 2, -s, s),
            box(BOSS_X - 1, SLOT_END, -s, s, -SLOT_UP / 2, SLOT_UP / 2),
        ]
    )
    return body + boss - slot


def side_button() -> Part:
    up, across = BUTTON
    face = Plane(origin=(BODY_X, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0))
    body = extrude(
        face * RectangleRounded(up, across, BUTTON_ROUND), BUTTON_TOP - BODY_X
    )
    body = chamfer(body.faces().sort_by(Axis.X)[-1].edges(), BUTTON_EDGE)
    under = body.faces().sort_by(Axis.X)[0].edges()
    return _with_stem(chamfer(under, 0.5), 0.5)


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


def trigger() -> Part:
    body = extrude(_blade_side(), amount=BLADE_W / 2, both=True)
    ends = body.faces().sort_by(Axis.Z)
    body = chamfer([*ends[0].edges(), *ends[-1].edges()], BLADE_EDGE)
    return _with_stem(body, 0.5)


def shapes() -> dict[str, Part]:
    """Each cap in its switch's frame."""
    return {TRIGGER: trigger(), SIDE_BUTTON: side_button()}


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
