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
        "mx-switch": 1,
        "keycap-1u": 1,
        "tact-13": 2,
        "usb-cable": 1,
    }
)
CONSUMABLES = ("silicone-wire", "glue", "grip-tape")


@dataclass(frozen=True)
class Wire:
    """One wire: its two ends and its path through the gun, in (x, z) at
    the depth of its groove's centre (y), or through the bay."""

    name: str
    start: str
    end: str
    pin: str  # the header pin, or "" for a wire between switches
    route: tuple[tuple[float, float, float], ...]

    @property
    def length(self) -> float:
        return sum(
            math.dist(a, b) for a, b in zip(self.route, self.route[1:], strict=False)
        )

    @property
    def cut(self) -> int:
        """Cut length: the path plus slack, rounded up to 5 mm."""
        return int(math.ceil((self.length + L.SLACK) / 5.0) * 5)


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
    toward the finger, turned so its clips face the sides (+-y)."""
    return Location(
        Plane(origin=(L.PLATE_X, 0, L.KEY_Z), x_dir=(1, 0, 0), z_dir=(0, 1, 0))
    )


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


def _button(name: str) -> Bought:
    x, z = L.BUTTONS[name]
    where = Location(
        Plane(origin=(x, L.BUTTON_BACK_Y, z), x_dir=(1, 0, 0), z_dir=(0, 1, 0))
    )
    return bought("tact-13", where, f"button {name}", NAME)


def pin_point(row: int, pin: int) -> tuple[float, float, float]:
    """The tip of a header pin, in the gun."""
    px, py, pz = esp32_pin_position(row, pin)
    tip = (px - ESP32_PIN_LEN + 0.5, py, pz)
    return tuple((body.board_location() * Location(tip)).position)


def _pin_name(row: int, pin: int) -> str:
    return ESP32_HEADER[row][pin - 1]


# -- the wires -------------------------------------------------------------------------


def _in_groove(name: str, fit: Fit) -> list[tuple[float, float, float]]:
    """A route's centreline at its groove's depth, rounded at the corners."""
    route = L.ROUTES[name]
    y = body.wire_radius(route["wires"]) + fit.clearance
    return [(x, y, z) for x, z in paths.sampled(route["path"], L.MIN_BEND, 2.0)]


def _to_pin(start: tuple[float, float, float], row: int, pin: int) -> list:
    """From a groove's end at the bay's back wall, across the bay to a pin."""
    tip = pin_point(row, pin)
    turn = (tip[0] - 2.0, start[1], start[2])
    return [turn, (tip[0] - 2.0, tip[1], tip[2]), tip]


def _switch_end(name: str, y: float) -> list[tuple[float, float, float]]:
    """A wire's last stretch to the trigger switch: over the switch's body
    from its groove's end, then down behind it to its pin."""
    x = L.PLATE_X - 1.5 - 5.0 - 2.3  # behind the body, at the pins
    pin_y = -1.0 if name == "trigger" else 1.5
    return [(x, y, L.OVER_SWITCH_Z), (x, pin_y, L.KEY_Z + 5.0)]


def _button_end(name: str, side: str) -> tuple[float, float, float]:
    """A button's leg on its `side`, beside the boss behind it."""
    x, z = L.BUTTONS[name]
    dx, dz = {"front": (2.6, 0.0), "back": (-2.6, 0.0), "down": (2.6, -2.0)}[side]
    return (x + dx, L.BUTTON_BACK_Y - 0.5, z + dz)


def wires(fit: Fit) -> list[Wire]:
    upper = _in_groove("upper", fit)  # bay -> button A
    between = _in_groove("between", fit)  # button A -> button B
    lower = _in_groove("lower", fit)  # bay -> switch
    gnd3 = _in_groove("gnd-3", fit)  # button B -> switch

    def rev(p):
        return list(reversed(p))

    def pin(name):
        return L.PINS[name]

    # Button B's wire passes button A's pocket over the boss behind it.
    x0, x1 = L.BUTTONS["A"][0] - 3.25, L.BUTTONS["A"][0] + 3.25
    y, z = upper[0][1], L.BUTTONS["A"][1] + 2.5
    over_a = [(x0 + 1.25, y, z), (x1 - 1.25, y, z)]
    return [
        Wire(
            "trigger",
            "trigger switch",
            "header",
            "IO13",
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
            "IO14",
            (
                _button_end("A", "front"),
                *rev(upper),
                *_to_pin(upper[0], *pin("button A")),
            ),
        ),
        Wire(
            "button B",
            "button B",
            "header",
            "IO15",
            (
                _button_end("B", "front"),
                *rev(between),
                *over_a,
                *rev(upper),
                *_to_pin(upper[0], *pin("button B")),
            ),
        ),
        Wire(
            "GND 1",
            "header",
            "button A",
            "GND",
            (*rev(_to_pin(upper[0], *pin("GND 1"))), *upper, _button_end("A", "front")),
        ),
        Wire(
            "GND 2",
            "button A",
            "button B",
            "",
            (_button_end("A", "back"), *between, _button_end("B", "front")),
        ),
        Wire(
            "GND 3",
            "button B",
            "trigger switch",
            "",
            (_button_end("B", "down"), *gnd3, *_switch_end("GND 3", gnd3[-1][1])),
        ),
    ]


def cable_route(fit: Fit) -> list[tuple[float, float, float]]:
    r = body.cable_radius(fit)
    return [(x, r, z) for x, z in paths.sampled(L.CABLE_PATH, L.MIN_BEND, 2.0)]


def cable_cores(fit: Fit) -> list[Wire]:
    end = cable_route(fit)[-1]
    return [
        Wire(
            core,
            "cable",
            "header",
            _pin_name(*L.PINS[core]),
            (end, *_to_pin(end, *L.PINS[core])),
        )
        for core in ("cable 5V", "cable GND")
    ]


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
            L.MIN_BEND,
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
        _button("A"),
        _button("B"),
        cable,
    ]
    ws = wires(fit) + cable_cores(fit)
    gun = SmallGun(printer, printed, parts, ws)
    gun.extras = {f"wire {w.name}": _wire_solid(w) for w in ws}
    gun.press_fits = {
        frozenset(p)
        for p in (
            ("ESP32-CAM", "camera"),  # the camera on its ribbon, on the board
            ("trigger switch", "keycap"),  # the keycap on the stem
            ("trigger switch", LEFT),  # the switch's own clips grip the lip
            ("trigger switch", RIGHT),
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
