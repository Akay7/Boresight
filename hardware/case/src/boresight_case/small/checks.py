"""The small gun's checks, run on its meshes: each returns a list of
Problems, empty when the gun passes, and names what to change."""

from __future__ import annotations

import math
from collections.abc import Mapping

import manifold3d as m3
import numpy as np

from boresight_case import checks as C
from boresight_case.checks import Problem
from boresight_case.geom import box, cylinder
from boresight_case.mesh import intersection_volume, to_manifold
from boresight_case.optics import view_frustum
from boresight_case.small import body, paths
from boresight_case.small import layout as L
from boresight_case.small.assembly import (
    LEFT,
    RIGHT,
    SmallGun,
    bare_side_switch,
    bare_trigger_switch,
)
from boresight_case.vendor import (
    ESP32_ANTENNA,
    MX_BELOW,
    MX_PINS,
    MX_PLATE,
    MX_TRAVEL,
    USB_CABLE_D,
)

HALVES = (LEFT, RIGHT)
# Parts each wire is soldered to: it may touch them.
WIRE_ENDS = {
    "trigger": ("trigger switch", "ESP32-CAM"),
    "button A": ("button A", "ESP32-CAM"),
    "button B": ("button B", "ESP32-CAM"),
    "GND 1": ("button A", "ESP32-CAM"),
    "GND 2": ("button A", "button B"),
    "GND 3": ("button B", "trigger switch"),
    "cable 5V": ("cable", "ESP32-CAM"),
    "cable GND": ("cable", "ESP32-CAM"),
}
ENCLOSED = ("ESP32-CAM", "trigger switch", "button A", "button B", "cable")
MOVES = [
    (s * 1.0 * (i == 0), s * 1.0 * (i == 1), s * 1.0 * (i == 2))
    for i in range(3)
    for s in (1, -1)
]


def meshes(gun: SmallGun) -> dict[str, m3.Manifold]:
    """Every part as a mesh: halves and bought parts by name, wires as
    "wire <name>"."""
    out = {n: to_manifold(p.shape) for n, p in gun.printed.items()}
    out.update({b.label: to_manifold(b.shape) for b in gun.bought})
    out.update({n: to_manifold(s) for n, s in gun.extras.items()})
    return out


def _closed(m: Mapping[str, m3.Manifold]) -> m3.Manifold:
    return m[LEFT] + m[RIGHT]


# -- printing --------------------------------------------------------------------------


def printing(gun: SmallGun) -> list[Problem]:
    out = []
    for name in HALVES:
        oriented = to_manifold(gun.printed[name].oriented())
        out += C.bed_fit(name, oriented, gun.printer.volume)
        out += C.overhangs(name, oriented, max_ledge=L.LEDGE_MAX)
    return out


def interference(gun: SmallGun, m: Mapping[str, m3.Manifold]) -> list[Problem]:
    parts = {n: mm for n, mm in m.items() if not n.startswith("wire ")}
    return C.interference(parts, gun.press_fits)


# -- what holds what -------------------------------------------------------------------


def rattle(
    gun: SmallGun, m: Mapping[str, m3.Manifold], by: float = 1.0
) -> list[Problem]:
    """Each enclosed part, moved `by` along each axis, runs into a half."""
    closed = _closed(m)
    out = []
    for name in ENCLOSED:
        part = m[name]
        rest = intersection_volume(part, closed)
        for d in MOVES:
            moved = part.translate([by * d[0], by * d[1], by * d[2]])
            if intersection_volume(moved, closed) < rest + 0.5:
                out.append(
                    Problem("rattle", (name,), f"moves {by:g} mm along {d} freely")
                )
    return out


def seam(gun: SmallGun, m: Mapping[str, m3.Manifold]) -> list[Problem]:
    """The halves have the same outline, so their seam faces meet all
    round, and the pegs enter their holes with the clearance all round."""
    out = []

    def outline(name):
        """The half's silhouette: its outer outline only, so the holes
        through one half (the side switches') do not count."""
        polys = m[name].rotate([-90, 0, 0]).project().to_polygons()
        return m3.CrossSection([max(polys, key=lambda p: abs(_area(p)))])

    left, right = outline(LEFT), outline(RIGHT)
    step = (left - right).area() + (right - left).area()
    outline = left.to_polygons()[0]
    if step / _perimeter(outline) > gun.printer.clearance:
        out.append(Problem("seam", HALVES, f"the outlines differ by {step:.1f} mm^2"))
    c = gun.printer.clearance
    for x, z in L.PEGS:
        peg = to_manifold(cylinder((x, 0.0, z), (0, 1, 0), L.PEG_D / 2, L.PEG_H))
        if intersection_volume(peg, m[LEFT]) > 0.01:
            out.append(
                Problem(
                    "seam", (LEFT,), f"the peg at ({x}, {z}) does not enter its hole"
                )
            )
        gap = peg.min_gap(m[LEFT], c + 0.5)
        if not c - 0.05 <= gap <= c + 0.05:
            out.append(
                Problem(
                    "seam", (LEFT,), f"the peg at ({x}, {z}) has {gap:.2f} mm round it"
                )
            )
    return out


def trigger_bears(gun: SmallGun, m: Mapping[str, m3.Manifold]) -> list[Problem]:
    """Pressed home, the switch's housing bears on the lip in both halves:
    its flange rests on both."""
    flange = to_manifold(
        box(L.PLATE_X, L.PLATE_X + 0.3, -7.8, 7.8, L.KEY_Z - 7.8, L.KEY_Z + 7.8)
    )
    out = []
    for name in HALVES:
        pushed = flange.translate([-0.05, 0, 0])
        if intersection_volume(pushed, m[name]) < 0.1:
            out.append(
                Problem(
                    "trigger",
                    ("trigger switch", name),
                    "the housing does not bear on the lip",
                )
            )
    return out


# -- putting it together ---------------------------------------------------------------


def _moves_in(
    part: m3.Manifold, out_dir: tuple[float, float, float], obstacle: m3.Manifold
) -> bool:
    """Whether `part` reaches its place along a straight line from
    `out_dir`, touching the obstacle no more on the way than at rest."""
    rest = intersection_volume(part, obstacle)
    for t in range(1, 31):
        moved = part.translate([t * d for d in out_dir])
        if intersection_volume(moved, obstacle) > rest + C.INTERFERENCE_TOLERANCE:
            return False
    return True


def switch_fits(gun: SmallGun, m: Mapping[str, m3.Manifold]) -> list[Problem]:
    """Each switch, without its clips, touches neither half (`interference`
    lets them overlap, for the clips), and has room for solder beyond its
    pins."""
    out = []
    room = L.PIN_ROOM - 0.2
    bare = {f"button {n}": bare_side_switch(n) for n in L.BUTTONS}
    bare["trigger switch"] = bare_trigger_switch()
    beyond = {
        f"button {n}": box(
            x - 2, x + 4, L.SIDE_PINS_Y - room, L.SIDE_PINS_Y, z - 5, z + 5
        )
        for n, (x, z) in L.BUTTONS.items()
    }
    end = L.PLATE_X - MX_PLATE - MX_BELOW - MX_PINS
    beyond["trigger switch"] = box(end - room, end, -4, 4, L.KEY_Z - 5, L.KEY_Z + 5)
    for name, part in bare.items():
        switch, solder = to_manifold(part.shape), to_manifold(beyond[name])
        for half in HALVES:
            v = intersection_volume(switch, m[half])
            if v > C.INTERFERENCE_TOLERANCE:
                out.append(
                    Problem("switch", (name, half), f"does not fit by {v:.1f} mm^3")
                )
            if intersection_volume(solder, m[half]) > 0.05:
                out.append(Problem("switch", (name, half), "no room for solder"))
    return out


def mouths(gun: SmallGun, m: Mapping[str, m3.Manifold]) -> list[Problem]:
    """Every wire that shares a groove passes with the others into the side
    switch's pocket: a ball as wide as the bundle rolls from the groove,
    under the plate's edge and into the pocket, touching neither half."""
    closed = _closed(m)
    z = L.ROUTES["upper"]["path"][-1][1]
    plate = L.SIDE_PLATE_Y - MX_PLATE  # its inner face
    out = []
    for x0, x1, name in L.MOUTHS:
        r = body.wire_radius(L.ROUTES[name]["wires"])
        ball = m3.Manifold.sphere(r, 48)
        y = plate - r - 0.05
        if name == "upper":  # along the recess, then up into the groove
            turn, top = x1 - r - 0.1, r + gun.printer.clearance
            path = [(x0 - 1.0 + t * (turn - x0 + 1.0) / 20, y) for t in range(21)]
            path += [(turn, y + t * (top - y) / 20) for t in range(21)]
        else:  # straight across, from pocket to pocket
            path = [(x0 - 1.0 + t * (x1 - x0 + 2.0) / 20, y) for t in range(21)]
        hit = max(
            intersection_volume(ball.translate([x, yy, z]), closed) for x, yy in path
        )
        if hit > 0.05:
            out.append(
                Problem("mouth", (name,), f"pinches its wires by {hit:.2f} mm^3")
            )
    return out


def cable_anchor(gun: SmallGun, m: Mapping[str, m3.Manifold]) -> list[Problem]:
    """The glue wells in the grip are open, leave glue round the jacket, and
    stay 3 mm inside the grip."""
    out = []
    wells = to_manifold(body.glue_wells())
    if intersection_volume(wells, m[LEFT]) > C.INTERFERENCE_TOLERANCE:
        out.append(Problem("cable", ("glue wells",), "are not open"))
    _, across, deep = L.GLUE_WELL
    if min(across / 2, deep / 2) < USB_CABLE_D / 2 + 1.0:
        out.append(Problem("cable", ("glue wells",), "leave no glue round the jacket"))

    def shadow(man):
        return man.rotate([-90, 0, 0]).project()

    polys = shadow(m[LEFT]).to_polygons()
    outline = m3.CrossSection([max(polys, key=lambda p: abs(_area(p)))])
    inner = outline.offset(-3.0, m3.JoinType.Round)
    if (shadow(wells) - inner).area() > 0.1:
        out.append(Problem("cable", ("glue wells",), "come too near the outside"))
    return out


def assembly_order(gun: SmallGun, m: Mapping[str, m3.Manifold]) -> list[Problem]:
    """The parts go in, in the order the parts list gives: the bare side
    switches and their keycaps from the outside of the left half (their
    clips give, so they are left out here); then everything else from the
    open seam side, past the switches already fitted; then the right half
    over it all. The side switches' pins stand clear of the seam, so their
    wires can be soldered in place."""
    out = []
    outward, seamward = (0.0, 1.0, 0.0), (0.0, -1.0, 0.0)
    for name in L.BUTTONS:
        switch = to_manifold(bare_side_switch(name).shape)
        for label, part in ((f"button {name}", switch), (f"keycap {name}", None)):
            if not _moves_in(part or m[label], outward, m[LEFT]):
                out.append(
                    Problem("assembly", (label,), "does not go in from the outside")
                )
        if switch.bounding_box()[1] > -2.0:
            out.append(
                Problem("assembly", (f"button {name}",), "its pins are out of reach")
            )
    fitted = m[LEFT] + m["button A"] + m["button B"]
    laid = ("ESP32-CAM", "camera", "trigger switch", "keycap", "cable")
    for name in laid:
        if not _moves_in(m[name], seamward, fitted):
            out.append(
                Problem("assembly", (name,), "does not go in from the seam side")
            )
    inside = m["button A"] + m["button B"]
    for name in laid:
        inside = inside + m[name]
    for name in (n for n in m if n.startswith("wire ")):
        inside = inside + m[name]
    if not _moves_in(m[RIGHT], seamward, inside):
        out.append(Problem("assembly", (RIGHT,), "does not close over the parts"))
    return out


# -- what moves ------------------------------------------------------------------------


KEYCAPS = {
    "keycap": (-1.0, 0.0, 0.0),
    "keycap A": (0.0, -1.0, 0.0),
    "keycap B": (0.0, -1.0, 0.0),
}


def travel(gun: SmallGun, m: Mapping[str, m3.Manifold]) -> list[Problem]:
    """Each keycap's full travel, along its switch's stem, clears both
    halves."""
    closed = _closed(m)
    out = []
    for name, d in KEYCAPS.items():
        cap = m[name]
        sweep = cap
        for k in range(1, 9):
            t = MX_TRAVEL * k / 8
            sweep = sweep + cap.translate([d[0] * t, d[1] * t, d[2] * t])
        if intersection_volume(sweep, closed) > C.INTERFERENCE_TOLERANCE:
            out.append(Problem("travel", (name,), "its travel runs into the body"))
    return out


def buttons(gun: SmallGun, m: Mapping[str, m3.Manifold]) -> list[Problem]:
    """Each button stands proud of the left side by the spec's amount, and
    sits within the thumb's reach."""
    out = []
    back = grip_back_at(m, L.GRIP_TOP_Z - 0.5)
    lo, hi = L.BUTTON_PROUD
    for name, (x, z) in L.BUTTONS.items():
        proud = m[f"keycap {name}"].bounding_box()[4] - L.HALF_W
        if not lo <= proud <= hi:
            out.append(
                Problem("button", (f"button {name}",), f"stands {proud:.2f} mm proud")
            )
        fwd, up = x - back, z - L.GRIP_TOP_Z
        if not (
            L.BUTTON_FORWARD[0] <= fwd <= L.BUTTON_FORWARD[1]
            and L.BUTTON_ABOVE[0] <= up <= L.BUTTON_ABOVE[1]
        ):
            out.append(
                Problem(
                    "button",
                    (f"button {name}",),
                    f"{fwd:.1f} mm forward, {up:.1f} mm up",
                )
            )
    return out


# -- the camera and the antenna --------------------------------------------------------


def view(gun: SmallGun, m: Mapping[str, m3.Manifold]) -> list[Problem]:
    cone = to_manifold(view_frustum("ov2640", (L.LENS_FRONT_X, 0, L.LENS_Z), 60.0))
    return C.overlapping(cone, {n: m[n] for n in HALVES}, "view", "ov2640", 0.05)


def antenna_solid() -> m3.Manifold:
    x0, x1, y0, y1, z0, z1 = ESP32_ANTENNA
    return to_manifold(body.board_location() * box(x0, x1, y0, y1, z0, z1))


def antenna(gun: SmallGun, m: Mapping[str, m3.Manifold]) -> list[Problem]:
    """No switch, button, wire or the cable within the clearance of the
    ESP32-CAM's antenna."""
    zone = antenna_solid()
    near = {n: mm for n, mm in m.items() if n.startswith("wire ")}
    near.update({n: m[n] for n in ("trigger switch", "button A", "button B", "cable")})
    return C.too_close("antenna", zone, near, L.ANTENNA_CLEAR, "antenna")


# -- the wires -------------------------------------------------------------------------


def wires_inside(gun: SmallGun, m: Mapping[str, m3.Manifold]) -> list[Problem]:
    """Each wire lies inside its tube: it touches neither half, nor any
    part but the ones it is soldered to."""
    out = []
    for w in gun.wires:
        wm = m[f"wire {w.name}"]
        for name, mm in m.items():
            if name.startswith("wire ") or name in WIRE_ENDS[w.name]:
                continue
            v = intersection_volume(wm, mm)
            if v > 0.5:
                out.append(
                    Problem("wire", (w.name, name), f"runs into it by {v:.2f} mm^3")
                )
    return out


def wiring(gun: SmallGun) -> list[Problem]:
    """Only the spec's pins, each at the board's camera end, away from the
    antenna."""
    out = []
    allowed = {"IO13", "IO14", "IO15", "5V", "GND"}
    for w in gun.wires:
        if w.pin and w.pin not in allowed:
            out.append(Problem("wiring", (w.name,), f"is on {w.pin}"))
    for name, (row, pin) in L.PINS.items():
        from boresight_case.small.assembly import pin_point

        if pin_point(row, pin)[2] < L.BOARD_CZ:
            out.append(Problem("wiring", (name,), "lands at the antenna end"))
    return out


def bends(gun: SmallGun) -> list[Problem]:
    """Every wire's route bends no tighter than MIN_BEND, and the cable no
    tighter than CABLE_BEND: their corners take arcs of that radius."""
    out = []
    runs = [(n, r["path"], L.MIN_BEND) for n, r in L.ROUTES.items()]
    for name, path, radius in [*runs, ("cable", L.CABLE_PATH, L.CABLE_BEND)]:
        try:
            paths.segments(path, radius)
        except ValueError as e:
            out.append(Problem("bend", (name,), str(e)))
    return out


def cable_path(gun: SmallGun, m: Mapping[str, m3.Manifold]) -> list[Problem]:
    """The cable enters through the grip's bottom face and turns at least
    180 degrees before the board."""
    out = []
    start, entry = L.CABLE_PATH[0], L.CABLE_PATH[1]
    bottom = m[LEFT].bounding_box()[2]
    if not (start[1] < bottom - 1.0 and entry[1] > bottom):
        out.append(
            Problem("cable", ("cable",), "does not enter through the grip's bottom")
        )
    turn = paths.total_turn(L.CABLE_PATH)
    if turn < 180.0:
        out.append(Problem("cable", ("cable",), f"turns only {turn:.0f} degrees"))
    return out


# -- the hand --------------------------------------------------------------------------


def _area(poly) -> float:
    p = np.asarray(poly)
    return 0.5 * float(
        np.dot(p[:, 0], np.roll(p[:, 1], 1)) - np.dot(p[:, 1], np.roll(p[:, 0], 1))
    )


def _perimeter(poly) -> float:
    p = np.asarray(poly)
    return float(np.linalg.norm(p - np.roll(p, 1, axis=0), axis=1).sum())


def _section(m: Mapping[str, m3.Manifold], z: float) -> list:
    """The closed gun's outline at height z, largest first."""
    polys = _closed(m).slice(z).to_polygons()
    return sorted(polys, key=lambda p: -abs(_area(p)))


def grip_back_at(m: Mapping[str, m3.Manifold], z: float) -> float:
    return float(min(np.asarray(p)[:, 0].min() for p in _section(m, z)))


def hand(gun: SmallGun, m: Mapping[str, m3.Manifold]) -> dict[str, float]:
    """The sizes the spec limits, measured on the model."""
    # The whole gun: the halves and the keycaps that stand out of them.
    whole = _closed(m) + m["keycap"] + m["keycap A"] + m["keycap B"]
    lo, hi = (
        np.asarray(whole.bounding_box()[:3]),
        np.asarray(whole.bounding_box()[3:]),
    )
    face = m["keycap"].bounding_box()[3]
    return {
        "reach": face - grip_back_at(m, L.KEY_Z),
        "grip length": L.GRIP_TOP_Z - lo[2],
        "girth": girth(m),
        "length": hi[0] - lo[0],
        "height": hi[2] - lo[2],
        "width": hi[1] - lo[1],
    }


def girth(m: Mapping[str, m3.Manifold]) -> float:
    """Round the grip, square to its lean, halfway along its straight run."""
    z = (L.GRIP_FRONT_RUN[0] + L.GRIP_FRONT_RUN[1]) / 2
    x = L.grip_mid_x(z)
    a = L.GRIP_LEAN
    # Turn the gun so the grip's axis is vertical, then slice through x, z.
    upright = _closed(m).rotate([0, -math.degrees(a), 0])
    height = x * math.sin(a) + z * math.cos(a)
    polys = sorted(upright.slice(height).to_polygons(), key=lambda p: -abs(_area(p)))
    return _perimeter(polys[0])


def hand_limits(gun: SmallGun, m: Mapping[str, m3.Manifold]) -> list[Problem]:
    s = hand(gun, m)
    out = []
    limits = {
        "reach": L.REACH,
        "grip length": L.GRIP_LENGTH,
        "girth": (0.0, L.GIRTH_MAX),
        "length": (0.0, L.ENVELOPE[0]),
        "height": (0.0, L.ENVELOPE[1]),
        "width": (0.0, L.ENVELOPE[2]),
    }
    for k, (lo, hi) in limits.items():
        if not lo <= s[k] <= hi:
            out.append(Problem("hand", (k,), f"{s[k]:.1f} mm, not {lo:g} to {hi:g}"))
    return out


def fasteners(gun: SmallGun) -> list[Problem]:
    banned = ("m3", "m2.5", "nut", "washer", "bolt", "screw")
    return [
        Problem("fastener", (b.label,), "the small gun has no fasteners")
        for b in gun.bought
        if any(b.key.startswith(k) or k in b.key for k in banned)
    ]


def everything(
    gun: SmallGun, m: Mapping[str, m3.Manifold] | None = None
) -> list[Problem]:
    """Every check, as `build-small` runs them."""
    m = m if m is not None else meshes(gun)
    out = printing(gun) + interference(gun, m) + rattle(gun, m) + seam(gun, m)
    out += trigger_bears(gun, m) + travel(gun, m) + buttons(gun, m) + view(gun, m)
    out += antenna(gun, m) + wires_inside(gun, m) + wiring(gun) + bends(gun)
    out += cable_path(gun, m) + hand_limits(gun, m) + fasteners(gun)
    out += assembly_order(gun, m) + switch_fits(gun, m) + mouths(gun, m)
    out += cable_anchor(gun, m)
    return out
