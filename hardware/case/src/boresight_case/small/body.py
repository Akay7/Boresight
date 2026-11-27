"""The small gun's two halves.

Each half is the side outline extruded from the seam (y = 0) out to its
flat outer side, with its edges on the bed chamfered. Everything inside
is cut from the seam face, so every pocket and groove opens upward when
the half lies on its outer side to print. The cuts both halves share are
symmetric about the seam; the grooves and button pockets are in the left
half only, and the right half carries the pegs and the buttons' backing.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from functools import cache

from build123d import (
    Axis,
    Face,
    Kind,
    Location,
    Part,
    Plane,
    Polygon,
    Wire,
    chamfer,
    extrude,
    mirror,
)

from boresight_case.geom import X, Y, box, cylinder, prism, union
from boresight_case.interfaces import Fit
from boresight_case.optics import view_frustum
from boresight_case.small import layout as L
from boresight_case.small.paths import groove, stroke
from boresight_case.vendor import (
    ESP32_BACK,
    ESP32_H,
    ESP32_MODULE,
    ESP32_MODULE_LEN,
    ESP32_PCB,
    ESP32_SD,
    ESP32_SD_LEN,
    ESP32_W,
    MX_BELOW,
    MX_CUTOUT,
    MX_PINS,
    MX_PLATE,
    OV2640_BODY,
    OV2640_BODY_T,
    OV2640_LENS_D,
    TACT,
    USB_CABLE_D,
)

# -- the outline -----------------------------------------------------------------------


def _bezier(pts: Sequence[tuple[float, float]], t: float) -> tuple[float, float]:
    """A point on a quadratic or cubic Bezier."""
    n = len(pts) - 1
    x = z = 0.0
    for i, (px, pz) in enumerate(pts):
        b = math.comb(n, i) * (1 - t) ** (n - i) * t**i
        x += b * px
        z += b * pz
    return x, z


def sample(path: Sequence, step: float = 2.5) -> list[tuple[float, float]]:
    """The path as points: lines by their ends, curves every `step` mm."""
    cur = path[0]
    out = [cur]
    for cmd in path[1:]:
        kind, pts = cmd[0], [cur, *cmd[1:]]
        if kind == "L":
            out.append(cmd[1])
        else:
            chord = sum(math.dist(a, b) for a, b in zip(pts, pts[1:], strict=False))
            n = max(2, math.ceil(chord / step))
            out += [_bezier(pts, i / n) for i in range(1, n + 1)]
        cur = cmd[-1]
    # Drop repeats: the polygon needs distinct points.
    clean = [out[0]]
    for p in out[1:]:
        if math.dist(p, clean[-1]) > 0.05:
            clean.append(p)
    if math.dist(clean[0], clean[-1]) < 0.05:
        clean.pop()
    return clean


def _wire(points: Sequence[tuple[float, float]]) -> Wire:
    # Plane.XZ: local (u, v) is the gun's (x, z).
    return (Plane.XZ * Polygon(*points, align=None)).faces()[0].outer_wire()


def _round(w: Wire, convex: float, concave: float, solid_inside: bool) -> Wire:
    """Round a wire's corners: closing (out, then back in) rounds the
    corners that turn into the solid, opening (in, then out) the ones that
    turn away. `solid_inside` is true for an outline, false for a hole."""
    s = 1 if solid_inside else -1
    w = w.offset_2d(s * concave, kind=Kind.ARC).offset_2d(-s * concave, kind=Kind.ARC)
    return w.offset_2d(-s * convex, kind=Kind.ARC).offset_2d(s * convex, kind=Kind.ARC)


@cache
def profile() -> Face:
    """The side outline with the trigger opening, on the plane y = 0."""
    outer = _round(_wire(sample(L.OUTLINE)), L.ROUND_CONVEX, L.ROUND_CONCAVE, True)
    hole = _round(_wire(sample(L.HOLE, 1.0)), L.HOLE_ROUND, L.HOLE_ROUND, False)
    return Face(outer, [hole])


# -- the slabs -------------------------------------------------------------------------


def _grip_wedge(side: int, back: bool) -> Part:
    """Cuts the grip's long edge on the bed from CHAMFER to GRIP_CHAMFER,
    along the straight stretch of its front or back line."""
    z0, z1 = L.GRIP_BACK_RUN if back else L.GRIP_FRONT_RUN
    line_x = L.grip_back_x if back else L.grip_front_x
    p0 = (line_x(z0), z0)
    p1 = (line_x(z1), z1)
    along = (p1[0] - p0[0], p1[1] - p0[1])
    length = math.hypot(*along)
    ax, az = along[0] / length, along[1] / length
    # The normal into the grip, in the side view.
    nx, nz = (az, -ax) if back else (-az, ax)
    if nx * (L.grip_mid_x(z0) - p0[0]) < 0:
        nx, nz = -nx, -nz
    c = L.GRIP_CHAMFER
    # In the plane (inward normal, outward y): the part beyond the chamfer.
    pts = [
        (-3.0, L.HALF_W - c - 3.0),
        (c + 3.0, L.HALF_W + 3.0),
        (-3.0, L.HALF_W + 3.0),
    ]
    wedge = prism((p0[0], 0.0, p0[1]), (nx, 0.0, nz), Y, pts, length)
    # prism extrudes along x_dir x y_dir; make sure that runs from p0 to p1.
    d = (nx * 0 - nz * 1, 0.0, nx * 1 - 0)  # (n x y) for n in the xz-plane
    if d[0] * ax + d[2] * az < 0:
        wedge = Location((ax * length, 0.0, az * length)) * wedge
    return wedge if side > 0 else mirror(wedge, Plane.XZ)


def _slab(side: int) -> Part:
    """The outline extruded from the seam to the outer side, its bed edges
    chamfered."""
    body = extrude(profile(), amount=L.HALF_W, dir=(0, side, 0))
    bed = body.faces().sort_by(Axis.Y)[-1 if side > 0 else 0]
    body = chamfer(bed.edges(), L.CHAMFER)
    return body - _grip_wedge(side, True) - _grip_wedge(side, False)


# -- the cuts both halves share --------------------------------------------------------


def board_location() -> Location:
    """The ESP32-CAM's own frame in the gun: back face at BOARD_BACK_X,
    turned 180 degrees about x so its antenna points down."""
    return Location(
        Plane(origin=(L.BOARD_BACK_X, 0, L.BOARD_CZ), x_dir=(1, 0, 0), z_dir=(0, 0, -1))
    )


def _board_pocket(fit: Fit) -> Part:
    c = fit.clearance
    x0 = L.BOARD_BACK_X
    top, bottom = L.BOARD_TOP_Z, L.BOARD_TOP_Z - ESP32_H
    w = ESP32_W / 2
    # The PCB in a slot: lips in front of and behind its edges.
    slot = box(x0 - c, x0 + ESP32_PCB + c, -w - c, w + c, bottom - c, top + c)
    # In front: the micro-SD slot under the camera, the parts along the
    # rest of the board, the camera, its lens and its ribbon.
    sd_top = top  # the 5V end is up
    sd = box(
        x0,
        x0 + ESP32_PCB + ESP32_SD + c,
        -7.0 - c,
        7.0 + c,
        top - ESP32_SD_LEN - c,
        sd_top - 0.5 + c,
    )
    front = box(
        x0,
        x0 + ESP32_PCB + 2.5 + c,
        -w + 1 - c,
        w - 1 + c,
        bottom + 1 - c,
        top - ESP32_SD_LEN + c,
    )
    s = OV2640_BODY / 2 + c
    cam_x = L.OV2640_BACK_X
    camera = box(
        cam_x - c, cam_x + OV2640_BODY_T + c, -s, s, L.LENS_Z - s, L.LENS_Z + s
    )
    fpc = box(
        x0 + ESP32_PCB, cam_x + 0.4 + c, -4.0 - c, 4.0 + c, L.LENS_Z - s - 6.5, L.LENS_Z
    )
    lens = cylinder(
        (cam_x, 0, L.LENS_Z), X, OV2640_LENS_D / 2 + c, L.NOSE_FRONT_X + 2 - cam_x
    )
    # Through the front wall only: the view beyond is checked, not cut.
    view = view_frustum(
        "ov2640", (L.LENS_FRONT_X, 0, L.LENS_Z), L.NOSE_FRONT_X + 1 - L.LENS_FRONT_X
    )
    # Behind: the module with its antenna, and the regulator and PSRAM.
    module = box(
        x0 - ESP32_MODULE - c,
        x0 + 0.01,
        -9.0 - c,
        9.0 + c,
        bottom - c,
        bottom + ESP32_MODULE_LEN,
    )
    back_parts = box(
        x0 - ESP32_BACK - c,
        x0 + 0.01,
        -8.5 - c,
        8.5 + c,
        bottom + ESP32_MODULE_LEN - 0.01,
        top - 1 + c,
    )
    bx0, bx1, bw, bz0, bz1 = L.BAY
    bay = box(bx0, bx1 + 0.01, -bw, bw, bz0, bz1)
    return union([slot, sd, front, camera, fpc, lens, view, module, back_parts, bay])


def _switch_pocket(fit: Fit) -> Part:
    """The 14 mm cut-out in a lip at the plate's thickness, and room behind
    it for the switch's body, pins and clips."""
    c = fit.clearance
    x = L.PLATE_X
    h = MX_CUTOUT / 2
    cutout = box(x - MX_PLATE - 0.01, x + 0.01, -h, h, L.KEY_Z - h, L.KEY_Z + h)
    r = 7.8 + c
    behind = box(
        x - MX_PLATE - MX_BELOW - MX_PINS - c,
        x - MX_PLATE,
        -r,
        r,
        L.KEY_Z - r,
        L.SWITCH_POCKET_TOP,
    )
    return cutout + behind


def shared_cuts(fit: Fit) -> Part:
    return _board_pocket(fit) + _switch_pocket(fit)


# -- the left half's own cuts, and the right half's additions --------------------------


def wire_radius(n: int) -> float:
    return L.WIRE_D / 2 * math.sqrt(n)


def cable_radius(fit: Fit) -> float:
    """A press fit on the cable's jacket."""
    return USB_CABLE_D / 2 - fit.interference


def _grooves(fit: Fit) -> Part:
    parts = []
    for route in L.ROUTES.values():
        r = wire_radius(route["wires"]) + fit.clearance
        parts.append(groove(route["path"], r, L.MIN_BEND))
    parts.append(groove(L.CABLE_PATH, cable_radius(fit), L.MIN_BEND))
    return union(parts)


def _button_pockets(fit: Fit) -> Part:
    c = fit.clearance
    b = TACT[0] / 2 + c
    parts = []
    for x, z in L.BUTTONS.values():
        parts.append(box(x - b, x + b, -0.01, L.BUTTON_FRONT_Y + c, z - b, z + b))
        parts.append(
            cylinder(
                (x, L.BUTTON_FRONT_Y, z), Y, 1.75 + c, L.HALF_W - L.BUTTON_FRONT_Y + 1
            )
        )
    return union(parts)


def _button_backs(fit: Fit) -> Part:
    """Bosses on the right half that reach across the seam to the buttons'
    backs, so a press bears on plastic, not on the solder joints."""
    s = 1.75
    return union(
        box(x - s, x + s, -0.01, L.BUTTON_BACK_Y - fit.clearance, z - s, z + s)
        for x, z in L.BUTTONS.values()
    )


def _pegs(fit: Fit) -> Part:
    return union(
        cylinder((x, -0.01, z), Y, L.PEG_D / 2, L.PEG_H + 0.01) for x, z in L.PEGS
    )


def _peg_holes(fit: Fit) -> Part:
    r = L.PEG_D / 2 + fit.clearance
    return union(cylinder((x, -0.01, z), Y, r, L.PEG_H + 0.5) for x, z in L.PEGS)


def _deboss(side: int) -> Part:
    """The lines and eyes cut into the outer side."""
    y0 = L.HALF_W - L.DEBOSS
    parts = [stroke(pts, L.STROKE / 2, y0, L.HALF_W + 1.0) for pts in L.STROKES]
    for (x, z), rx, rz in L.EYES:
        n = 24
        oval = [
            (
                x + rx * math.cos(2 * math.pi * i / n),
                z + rz * math.sin(2 * math.pi * i / n),
            )
            for i in range(n)
        ]
        parts.append(
            extrude(
                Plane.XZ.offset(-y0) * Polygon(*oval, align=None),
                amount=L.DEBOSS + 1.0,
                dir=(0, 1, 0),
            )
        )
    cut = union(parts)
    return cut if side > 0 else mirror(cut, Plane.XZ)


@cache
def halves(fit: Fit | None = None) -> tuple[Part, Part]:
    """The left half (y >= 0) and the right half (y <= 0), in the gun."""
    fit = fit or Fit()
    shared = shared_cuts(fit)
    left = (
        _slab(1)
        - shared
        - _grooves(fit)
        - _button_pockets(fit)
        - _peg_holes(fit)
        - _deboss(1)
    )
    right = _slab(-1) - shared - _deboss(-1)
    right = right + _pegs(fit) + _button_backs(fit)
    return left, right


__all__ = ["board_location", "halves", "profile", "sample"]
