"""The small gun's checks, run on its meshes: each returns a list of
Problems, empty when the gun passes, and names what to change."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence

import manifold3d as m3
import numpy as np
from build123d import Part

from boresight_case import checks as C
from boresight_case.checks import Problem
from boresight_case.geom import box, cylinder
from boresight_case.mesh import intersection_volume, to_manifold
from boresight_case.optics import view_frustum
from boresight_case.small import body, caps, paths
from boresight_case.small import layout as L
from boresight_case.small.assembly import LEFT, RIGHT, SmallGun
from boresight_case.vendor import (
    ESP32_ANTENNA,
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
    "capacitor +": ("capacitor", "ESP32-CAM"),
    "capacitor -": ("capacitor", "ESP32-CAM"),
}
ENCLOSED = (
    "ESP32-CAM",
    "camera",
    "trigger switch",
    "button A",
    "button B",
    "cable",
    "capacitor",
)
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


WALL = 1.0  # the least plastic between any pocket and the outside
# Where the closed gun is open on purpose, in (x, z): the lens, the
# trigger's switch in its opening's back edge, and the cable's way in.
OPEN = (
    (L.LENS_FRONT_X - 3.0, 99.0, L.LENS_Z - 12.0, 99.0),
    (L.PLATE_X - 3.0, L.PLATE_X + 3.0, L.KEY_Z - 9.0, L.KEY_Z + 9.0),
    (-110.0, -70.0, -99.0, L.GRIP_BOTTOM_Z + 3.0),
)


def shell(gun: SmallGun, m: Mapping[str, m3.Manifold]) -> list[Problem]:
    """Nothing but the lens, the trigger, the cable, the side buttons and the
    two lights' windows opens through the outside, or comes within a wall of
    it."""
    openings = m3.CrossSection()
    for x0, x1, z0, z1 in OPEN:
        # A section cut across y shows x to the right and z upward.
        openings += m3.CrossSection.square([x1 - x0, z1 - z0]).translate([x0, z0])
    windows = body.light_windows(L.LIGHT_D + 2 * WALL + 0.2)
    windows = to_manifold(windows).rotate([-90, 0, 0])
    out = []
    for name, side in ((LEFT, 1), (RIGHT, -1)):
        solid = to_manifold(body._slab(side)).rotate([-90, 0, 0])
        half = m[name].rotate([-90, 0, 0])
        worst, where = 0.0, ""
        # As far as a wall's thickness from the side; its marks are shallower.
        depths = np.arange(0.25, L.HALF_W - L.DEBOSS - 0.1, 0.5)
        for d in (*depths, L.HALF_W - WALL):
            whole = solid.slice(float(-side * d))
            cut = whole - half.slice(float(-side * d)) - openings
            cut -= windows.slice(float(-side * d))
            if d < L.HALF_W - WALL:  # near the outline
                cut = cut - whole.offset(-WALL, m3.JoinType.Round)
            if side > 0:
                w = L.SIDE_WELL_HALF + 0.1
                for x, z in L.BUTTONS.values():
                    cut -= m3.CrossSection.square([2 * w, 2 * w], True).translate(
                        [x, z]
                    )
            for piece in cut.decompose():
                if piece.area() > max(worst, 0.2):
                    x0, z0, x1, z1 = piece.bounds()
                    worst = piece.area()
                    where = f"at x {(x0 + x1) / 2:.0f}, z {(z0 + z1) / 2:.0f}"
        if worst:
            detail = f"has less than {WALL:g} mm of wall, or a hole, {where}"
            out.append(Problem("shell", (name,), detail))
    return out


# -- what holds what -------------------------------------------------------------------


def rattle(
    gun: SmallGun, m: Mapping[str, m3.Manifold], by: float = 1.0
) -> list[Problem]:
    """Each enclosed part, moved `by` along each axis, runs into a half."""
    closed = _closed(m)
    out = []
    for name in ENCLOSED:
        part = m[name]
        # Behind the camera is the board's card slot, with foam between.
        held = closed + m["ESP32-CAM"] if name == "camera" else closed
        rest = intersection_volume(part, held)
        for d in MOVES:
            moved = part.translate([by * d[0], by * d[1], by * d[2]])
            if intersection_volume(moved, held) < rest + 0.5:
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


# -- the cable's hold ------------------------------------------------------------------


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


def cap_room(gun: SmallGun, m: Mapping[str, m3.Manifold]) -> list[Problem]:
    """Each keycap keeps room round it at rest and all the way down, and
    under it when pressed: a print is never as open as its drawing."""
    closed = _closed(m)
    out = []
    for name, d in KEYCAPS.items():
        if _crowded(m[name], d, closed):
            detail = f"has less than {L.CAP_ROOM} mm round it, or "
            detail += f"{L.CAP_ROOM_UNDER} mm under it when pressed"
            out.append(Problem("cap room", (name,), detail))
    # And enough of the side is left round the wells to print and to last.
    outer = _slab_face()
    w = L.SIDE_WELL_HALF
    for name, (x, z) in L.BUTTONS.items():
        around = m3.CrossSection.square([2 * w + 2, 2 * w + 2], True)
        if (around.translate([x, z]) - outer).area() > 0.01:
            detail = "comes within 1 mm of the side's edge"
            out.append(Problem("cap room", (f"button {name}",), detail))
    return out


def _crowded(cap: m3.Manifold, d: Sequence[float], closed: m3.Manifold) -> bool:
    """Whether a cap pressed along `d` comes nearer the body than its room."""
    across = [i for i in range(3) if d[i] == 0]
    moved = [cap.translate([(MX_TRAVEL + L.CAP_ROOM_UNDER) * c for c in d])]
    for k in range(9):
        t = MX_TRAVEL * k / 8
        for i in across:
            for s in (1, -1):
                v = [t * c for c in d]
                v[i] += s * L.CAP_ROOM
                moved.append(cap.translate(v))
    room = sum(moved, m3.Manifold())
    return intersection_volume(room, closed) > C.INTERFERENCE_TOLERANCE


def printed_caps(
    gun: SmallGun,
    m: Mapping[str, m3.Manifold],
    shapes: Mapping[str, Part] | None = None,
) -> list[Problem]:
    """The printed trigger and side button print without support, and have
    the same room in the gun as the keycaps they replace."""
    from boresight_case.buildability.printing import faults

    shapes = shapes if shapes is not None else caps.shapes(gun.printer)
    closed = _closed(m)
    out = []
    for name, shape in shapes.items():
        lying = to_manifold(caps.oriented(name, shape))
        out += C.bed_fit(name, lying, gun.printer.volume)
        out += [Problem("printing", (name,), f) for f in faults(lying)]
    for name, (shape, d) in caps.placed(shapes).items():
        if _crowded(to_manifold(shape), d, closed):
            detail = f"printed, has less than {L.CAP_ROOM} mm of room"
            out.append(Problem("cap room", (name,), detail))
    return out


def _slab_face() -> m3.CrossSection:
    """The left side's flat outer face, inside its chamfer, uncut."""
    solid = to_manifold(body._slab(1)).rotate([-90, 0, 0])
    return solid.slice(-(L.HALF_W - L.DEBOSS / 100))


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
    """Nothing of the gun is in the picture, even with the camera askew."""
    lens = (L.LENS_FRONT_X, 0, L.LENS_Z)
    cone = to_manifold(
        view_frustum("ov2640", lens, 60.0, margin_deg=L.VIEW_SPARE_DEG - 1.0)
    )
    return C.overlapping(cone, {n: m[n] for n in HALVES}, "view", "ov2640", 0.05)


def antenna_solid() -> m3.Manifold:
    x0, x1, y0, y1, z0, z1 = ESP32_ANTENNA
    return to_manifold(body.board_location() * box(x0, x1, y0, y1, z0, z1))


def antenna(gun: SmallGun, m: Mapping[str, m3.Manifold]) -> list[Problem]:
    """No switch, button, wire or the cable within the clearance of the
    ESP32-CAM's antenna."""
    zone = antenna_solid()
    near = {n: mm for n, mm in m.items() if n.startswith("wire ")}
    near.update({n: m[n] for n in ENCLOSED if n != "ESP32-CAM"})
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
    """Every check of this gun's own shape. What it takes to build it is
    checked from its plan (`buildability.plans.small`)."""
    m = m if m is not None else meshes(gun)
    out = printing(gun) + interference(gun, m) + rattle(gun, m) + seam(gun, m)
    out += (
        trigger_bears(gun, m)
        + travel(gun, m)
        + cap_room(gun, m)
        + printed_caps(gun, m)
        + buttons(gun, m)
        + view(gun, m)
    )
    out += antenna(gun, m) + wires_inside(gun, m) + wiring(gun) + bends(gun)
    out += cable_path(gun, m) + hand_limits(gun, m) + fasteners(gun)
    out += cable_anchor(gun, m) + shell(gun, m)
    return out
