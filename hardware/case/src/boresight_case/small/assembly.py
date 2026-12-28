"""The small gun put together: the two halves, the parts they hold, and
each wire's path."""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field
from functools import cache

from build123d import Location, Part, Plane, Pos, Sphere

from boresight_case.config import Printer
from boresight_case.geom import box, cylinder, union
from boresight_case.interfaces import Fit
from boresight_case.model import PETG, Bought, Printed, bought
from boresight_case.small import body, paths
from boresight_case.small import layout as L
from boresight_case.vendor import (
    ESP32_HEADER,
    ESP32_PIN_LEN,
    MX_PIN_AT,
    VENDOR,
    esp32_pin_position,
)

NAME = "small-esp32-cam"
LEFT, RIGHT = "small-left", "small-right"
# What the small gun may hold: anything else is a mistake (spec).
ALLOWED = Counter(
    {
        "esp32-cam": 1,
        "ov2640": 1,
        "mx-switch": 3,
        "keycap-1u": 3,
        "usb-cable": 1,
        "capacitor": 1,
    }
)
CONSUMABLES = ("silicone-wire", "camera-foam", "glue", "hot-glue", "grip-tape")


@dataclass(frozen=True)
class Wire:
    """One wire: its two ends and its path through the gun, in (x, z) at
    the depth of its groove's centre (y), or through the bay."""

    name: str
    start: str
    end: str
    pin: str  # the header pin, or "" for a wire between switches
    route: tuple[tuple[float, float, float], ...]
    slack: float = L.SLACK  # added to its path when cut
    diameter: float = L.WIRE_D

    @property
    def length(self) -> float:
        return sum(
            math.dist(a, b) for a, b in zip(self.route, self.route[1:], strict=False)
        )

    @property
    def cut(self) -> int:
        """Cut length: the path plus slack, rounded up to 5 mm."""
        return int(math.ceil((self.length + self.slack) / 5.0) * 5)


@dataclass
class SmallGun:
    printer: Printer
    printed: dict[str, Printed]
    bought: list[Bought]
    wires: list[Wire]
    # Solids for the checks: each wire, and the cable along its path.
    extras: dict[str, Part] = field(default_factory=dict)
    press_fits: set[frozenset[str]] = field(default_factory=set)

    @property
    def name(self) -> str:
        return NAME

    def bought_by_label(self) -> dict[str, Bought]:
        return {b.label: b for b in self.bought}

    def part_counts(self) -> Counter:
        return Counter(p.part for p in self.printed.values())


class SmallGunError(ValueError):
    pass


# -- where the parts go ----------------------------------------------------------------


def switch_location() -> Location:
    """The MX switch: its plate face on the opening's back edge, its stem
    toward the finger, turned so its clips face the sides (+-y) and its pins
    are at the top."""
    return Location(
        Plane(origin=(L.PLATE_X, 0, L.KEY_Z), x_dir=(1, 0, 0), z_dir=(0, -1, 0))
    )


def bare_trigger_switch() -> Bought:
    """The trigger's switch without its clips."""
    return bought("mx-switch", switch_location(), "trigger switch", NAME)


def _switch(fit: Fit) -> Bought:
    """The switch, with its clips modelled: tabs just behind the lip that
    keep it from coming out forward."""
    b = bought("mx-switch", switch_location(), "trigger switch", NAME)
    x = L.PLATE_X - 1.5  # the lip's back face (MX_PLATE)
    h = 7.0
    clips = union(
        box(x - 1.0, x, s * h, s * (h + L.MX_CLIP), L.KEY_Z - 2.5, L.KEY_Z + 2.5)
        for s in (1, -1)
    )
    return Bought(b.key, b.shape + clips, b.label, b.module)


def _side_location(name: str, y: float) -> Location:
    """A side switch's frame (or its keycap's) at `y`: its stem toward +y,
    out of the left side."""
    x, z = L.BUTTONS[name]
    return Location(Plane(origin=(x, y, z), x_dir=(0, 1, 0), z_dir=(1, 0, 0)))


def bare_side_switch(name: str) -> Bought:
    """A spare button's MX switch without its clips, which give as it is
    pushed in."""
    return bought(
        "mx-switch", _side_location(name, L.SIDE_PLATE_Y), f"button {name}", NAME
    )


def _side_switch(name: str) -> Bought:
    """A spare button's MX switch, its clips modelled behind the plate."""
    b = bought(
        "mx-switch", _side_location(name, L.SIDE_PLATE_Y), f"button {name}", NAME
    )
    x, z = L.BUTTONS[name]
    y = L.SIDE_PLATE_Y - 1.5  # the plate's inner face (MX_PLATE)
    h = 7.0
    clips = union(
        box(x + s * h, x + s * (h + L.MX_CLIP), y - 1.0, y, z - 2.5, z + 2.5)
        for s in (1, -1)
    )
    return Bought(b.key, b.shape + clips, b.label, b.module)


def _side_keycap(name: str) -> Bought:
    return bought(
        "keycap-1u", _side_location(name, L.SIDE_KEYCAP_Y), f"keycap {name}", NAME
    )


def pin_point(row: int, pin: int) -> tuple[float, float, float]:
    """The tip of a header pin, in the gun."""
    px, py, pz = esp32_pin_position(row, pin)
    tip = (px - ESP32_PIN_LEN + 0.5, py, pz)
    return tuple((body.board_location() * Location(tip)).position)


def _pin_name(row: int, pin: int) -> str:
    return ESP32_HEADER[row][pin - 1]


# -- the wires -------------------------------------------------------------------------


def _in_groove(name: str, fit: Fit) -> list[tuple[float, float, float]]:
    """A route's centreline, one wire deep in its groove, rounded at the
    corners. `body.BUNDLE` sizes the groove for every wire that shares it."""
    route = L.ROUTES[name]
    y = L.WIRE_D / 2 + fit.clearance
    if name == "between":  # from pocket to pocket, in the right half's recess
        return [(x, IN_Y, z) for x, z in route["path"]]
    line = [(x, y, z) for x, z in paths.sampled(route["path"], L.MIN_BEND, 2.0)]
    if name == "upper":  # down into the recess before button A's pocket
        x1, (x, z) = L.MOUTHS[0][1], route["path"][-1]
        line = [p for p in line if p[0] > x1 - 0.3]
        line += [(x1 - 0.3, y, z), (x + 0.6, IN_Y, z), (x, IN_Y, z)]
    if name == "gnd-3":  # up out of the recess below button B's pocket
        (xa, za), (xb, zb) = route["path"]
        k = 0.32
        line = [
            (xa, IN_Y, za),
            (xa + k * (xb - xa), y, za + k * (zb - za)),
            line[-1],
        ]
    return line


def _to_pin(start: tuple[float, float, float], row: int, pin: int) -> list:
    """From a groove's end at the bay's back wall, across the bay to a pin."""
    tip = pin_point(row, pin)
    turn = (tip[0] - 2.0, start[1], start[2])
    return [turn, (tip[0] - 2.0, tip[1], tip[2]), tip]


def _switch_end(name: str, y: float) -> list[tuple[float, float, float]]:
    """A wire's last stretch to the trigger switch: over the switch's body
    from its groove's end, then down behind it to its pin."""
    x = L.PLATE_X - 1.5 - 5.0 - 2.3  # behind the body, at the pins
    # Seen from the finger, the gun's left (+y) is on the right.
    pin_y, up = MX_PIN_AT[0 if name == "trigger" else 1]
    return [(x, y, L.OVER_SWITCH_Z), (x, pin_y, L.KEY_Z + up)]


# Inside a side switch's pocket, wires run at this depth and over the
# switch's body at this height, and down its front or back through the gap
# beside it.
IN_Y = L.SIDE_PLATE_Y - 1.5 - 1.0
OVER_Z = -4.5


def _gap_x(name: str, side: str) -> float:
    x, _ = L.BUTTONS[name]
    # Midway between the clips (7.6 mm out) and the pocket's wall.
    off = (7.6 + 7.8 + 0.25 + L.SIDE_POCKET_SPARE) / 2
    return x + off if side == "front" else x - off


def _side_pin(name: str, which: str) -> list[tuple[float, float, float]]:
    """From a side switch's pin up past its body to the wire height, in
    that order."""
    x, z = L.BUTTONS[name]
    # Seen from the left, the gun's front (+x) is on the left.
    right, up = MX_PIN_AT[1 if which == "signal" else 0]
    px = x - right
    py = L.SIDE_PINS_Y + 1.7
    return [(px, py, z + up), (px, py, OVER_Z), (px, IN_Y, OVER_Z)]


def _gap(name: str, side: str) -> list[tuple[float, float, float]]:
    """Down a side switch's front or back gap, from over its body to the
    height of the groove beside it."""
    x = _gap_x(name, side)
    return [(x, IN_Y, OVER_Z), (x, IN_Y, L.ROUTES["between"]["path"][0][1])]


def wires(fit: Fit) -> list[Wire]:
    upper = _in_groove("upper", fit)  # bay -> button A
    between = _in_groove("between", fit)  # button A -> button B
    lower = _in_groove("lower", fit)  # bay -> trigger switch
    gnd3 = _in_groove("gnd-3", fit)  # button B -> trigger switch

    def rev(p):
        return list(reversed(p))

    def pin(name):
        return L.PINS[name]

    a_front, a_back, b_front = _gap("A", "front"), _gap("A", "back"), _gap("B", "front")
    b_down = [
        (_gap_x("B", "front"), IN_Y, OVER_Z),
        (_gap_x("B", "front"), IN_Y, L.ROUTES["gnd-3"]["path"][0][1] + 1.6),
    ]
    to_header = [*rev(upper), *_to_pin(upper[0], *pin("button A"))]
    return [
        Wire(
            "trigger",
            "trigger switch",
            "header",
            _pin_name(*pin("trigger")),
            (
                *rev(_switch_end("trigger", lower[-1][1])),
                *rev(lower),
                *_to_pin(lower[0], *pin("trigger")),
            ),
        ),
        Wire(
            "button A",
            "button A",
            "header",
            _pin_name(*pin("button A")),
            (*_side_pin("A", "signal"), *a_front, *to_header),
        ),
        Wire(
            "button B",
            "button B",
            "header",
            _pin_name(*pin("button B")),
            (
                *_side_pin("B", "signal"),
                *b_front,
                *rev(between),
                *rev(a_back),
                *a_front,
                *rev(upper),
                *_to_pin(upper[0], *pin("button B")),
            ),
        ),
        Wire(
            "GND 1",
            "header",
            "button A",
            _pin_name(*pin("GND 1")),
            (
                *rev(_to_pin(upper[0], *pin("GND 1"))),
                *upper,
                *rev(a_front),
                *rev(_side_pin("A", "gnd")),
            ),
        ),
        Wire(
            "GND 2",
            "button A",
            "button B",
            "",
            (
                *_side_pin("A", "gnd"),
                *a_back,
                *between,
                *rev(b_front),
                *rev(_side_pin("B", "gnd")),
            ),
        ),
        Wire(
            "GND 3",
            "button B",
            "trigger switch",
            "",
            (
                *_side_pin("B", "gnd"),
                *b_down,
                *gnd3,
                *_switch_end("GND 3", gnd3[-1][1]),
            ),
        ),
    ]


def terminals() -> list[tuple[str, str, tuple, str]]:
    """(part, pin, where, net) for every pin a wire is soldered to: all of
    the board's, each switch's two, and the capacitor's legs."""
    out = [
        ("ESP32-CAM", f"{name}, pin {n} of row {row:+d}", pin_point(row, n), name)
        for row, names in ESP32_HEADER.items()
        for n, name in enumerate(names, 1)
    ]
    for name in L.BUTTONS:
        for which in ("signal", "gnd"):
            at = _side_pin(name, which)[0]
            out.append((f"button {name}", f"{which} pin", at, ""))
    for name, which in (("trigger", "signal"), ("GND 3", "gnd")):
        at = _switch_end(name, 0.0)[-1]
        out.append(("trigger switch", f"{which} pin", at, ""))
    for leg in capacitor_legs():
        out.append(("capacitor", leg.name, leg.route[0], leg.pin))
    return out


def cable_route(fit: Fit) -> list[tuple[float, float, float]]:
    r = body.cable_radius(fit)
    return [(x, r, z) for x, z in paths.sampled(L.CABLE_PATH, L.CABLE_BEND, 2.0)]


def cable_cores(fit: Fit) -> list[Wire]:
    end = cable_route(fit)[-1]
    # Up out of the cable's tube into the bay, then across to the pin.
    up = (end[0], end[1], L.BAY[3] + 2.0)
    return [
        Wire(
            core,
            "cable",
            "header",
            _pin_name(*L.PINS[core]),
            (end, up, *_to_pin(up, *L.PINS[core])),
        )
        for core in ("cable 5V", "cable GND")
    ]


def capacitor_legs() -> list[Wire]:
    """The capacitor's own legs, bent to the pins it is soldered to."""
    end = L.CAP_Y0
    out = []
    for name, side in (("capacitor +", 1), ("capacitor -", -1)):
        z = L.CAP_Z + side * L.CAP_LEG
        tip = pin_point(*L.PINS[name])
        turn = end - 2.0
        out.append(
            Wire(
                name,
                "capacitor",
                "header",
                _pin_name(*L.PINS[name]),
                ((L.CAP_X, end, z), (L.CAP_X, turn, z), (L.BAY[0], turn, z), tip),
                slack=0.0,
                diameter=L.CAP_LEG_D,
            )
        )
    return out


WIRE_MODEL_R = L.WIRE_D / 2 - 0.1  # a little thin, so a touch is not a clash


def _wire_solid(w: Wire) -> Part:
    """The wire as a chain of round segments."""
    pts = [
        p
        for i, p in enumerate(w.route)
        if i == 0 or math.dist(p, w.route[i - 1]) > 0.05
    ]
    segs = []
    for a, b in zip(pts, pts[1:], strict=False):
        d = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
        segs.append(cylinder(a, d, WIRE_MODEL_R, math.dist(a, b)))
    joints = [Pos(*p) * Sphere(WIRE_MODEL_R) for p in pts[1:-1]]
    return union(segs + joints)


# -- the gun ---------------------------------------------------------------------------


@cache
def build(printer: Printer | None = None) -> SmallGun:
    printer = printer or Printer()
    fit = Fit.of(printer)
    left, right = body.halves(fit)
    printed = {
        LEFT: Printed(
            LEFT, left, (0, -1, 0), NAME, "core", PETG, perimeters=4, infill=25
        ),
        RIGHT: Printed(
            RIGHT, right, (0, 1, 0), NAME, "core", PETG, perimeters=4, infill=25
        ),
    }
    cable = Bought(
        "usb-cable",
        paths.tube(
            L.CABLE_PATH,
            body.cable_radius(fit) + fit.interference,
            L.CABLE_BEND,
            body.cable_radius(fit),
        ),
        "cable",
        NAME,
    )
    parts = [
        bought("esp32-cam", body.board_location(), "ESP32-CAM", NAME),
        bought("ov2640", Location((L.OV2640_BACK_X, 0, L.LENS_Z)), "camera", NAME),
        _switch(fit),
        bought("keycap-1u", Location((L.KEYCAP_BASE_X, 0, L.KEY_Z)), "keycap", NAME),
        _side_switch("A"),
        _side_keycap("A"),
        _side_switch("B"),
        _side_keycap("B"),
        cable,
        bought(
            "capacitor",
            Location(
                Plane(
                    origin=(L.CAP_X, L.CAP_Y0, L.CAP_Z),
                    x_dir=(0, 1, 0),
                    z_dir=(0, 0, 1),
                )
            ),
            "capacitor",
            NAME,
        ),
    ]
    ws = wires(fit) + cable_cores(fit) + capacitor_legs()
    gun = SmallGun(printer, printed, parts, ws)
    gun.extras = {f"wire {w.name}": _wire_solid(w) for w in ws}
    gun.press_fits = {
        frozenset(p)
        for p in (
            ("ESP32-CAM", LEFT),  # the ridges in its slot squeeze it
            ("ESP32-CAM", RIGHT),
            ("ESP32-CAM", "camera"),  # the camera on its ribbon, on the board
            ("trigger switch", "keycap"),  # the keycap on the stem
            ("trigger switch", LEFT),  # the switch's own clips grip the lip
            ("trigger switch", RIGHT),
            ("button A", "keycap A"),
            ("button B", "keycap B"),
            ("button A", LEFT),  # their clips grip the plate
            ("button B", LEFT),
            ("cable", LEFT),  # the groove is a press fit on the jacket,
            ("cable", RIGHT),  # which the closed halves squeeze
        )
    }
    check_parts(gun)
    return gun


def check_parts(gun: SmallGun) -> None:
    """The gun holds only what the spec lists."""
    have = Counter(b.key for b in gun.bought)
    extra = have - ALLOWED
    if extra:
        names = ", ".join(sorted(extra))
        raise SmallGunError(f"the small gun holds only its listed parts; not {names}")
    if set(gun.printed) != {LEFT, RIGHT}:
        raise SmallGunError(
            f"the small gun prints two halves, not {sorted(gun.printed)}"
        )
    for key in have:
        assert key in VENDOR
