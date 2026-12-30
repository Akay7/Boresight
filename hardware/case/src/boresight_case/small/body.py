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
    loft,
    mirror,
)

from boresight_case.geom import X, Y, Z, box, cylinder, prism, union
from boresight_case.interfaces import Fit
from boresight_case.optics import view_frustum
from boresight_case.small import layout as L
from boresight_case.small.paths import groove, stroke
from boresight_case.vendor import (
    ESP32_BACK,
    ESP32_FRONT_LEN,
    ESP32_H,
    ESP32_MODULE,
    ESP32_MODULE_LEN,
    ESP32_PCB,
    ESP32_PIN1,
    ESP32_SD,
    ESP32_SD_HALF_W,
    ESP32_SD_LEN,
    ESP32_W,
    MX_BELOW,
    MX_CUTOUT,
    MX_PINS,
    MX_PLATE,
    OV2640_BODY,
    OV2640_BODY_T,
    OV2640_LENS_D,
    OV2640_RING_D,
    OV2640_RING_L,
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


def grip_inset(y: float) -> float:
    """How far the round grip's surface is inside the outline, `y` out from
    the seam: an arc, then 45 degrees to the flat strip on the bed."""
    r = L.GRIP_ROUND
    lean = r * (1 - math.sqrt(0.5))  # the arc's inset where it reaches 45 degrees
    slope = (L.GRIP_DEPTH - L.GRIP_FLAT) / 2 - lean  # what is left, at 45 degrees
    start = L.HALF_W - slope - r * math.sqrt(0.5)
    if y <= start:
        return 0.0
    if y >= L.HALF_W - slope:
        return lean + y - (L.HALF_W - slope)
    return r - math.sqrt(r * r - (y - start) ** 2)


def _grip_round(side: int, back: bool) -> Part:
    """Cuts the grip's front or back to its round, along its straight run;
    at the run's ends it blends into the plain chamfer."""
    z0, z1 = L.GRIP_BACK_RUN if back else L.GRIP_FRONT_RUN
    line_x = L.grip_back_x if back else L.grip_front_x
    length = (z0 - z1) / math.cos(L.GRIP_LEAN)
    inward = 1 if back else -1
    normal = (inward * math.cos(L.GRIP_LEAN), 0.0, -inward * math.sin(L.GRIP_LEAN))
    blend = [L.GRIP_BLEND * i / 6 for i in range(7)]
    ys = [L.HALF_W * i / 24 for i in range(25)] + [L.HALF_W + 1.0]

    def section(s: float) -> Face:
        t = min(s, length - s, L.GRIP_BLEND) / L.GRIP_BLEND
        t = t * t * (3 - 2 * t)
        z = z0 - s * math.cos(L.GRIP_LEAN)

        def point(d: float, y: float) -> tuple[float, float, float]:
            return (line_x(z) + d * normal[0], side * y, z + d * normal[2])

        # Just outside the plain chamfer at the ends, so no faces coincide.
        plain = [max(0.0, y - L.HALF_W + L.CHAMFER) - 0.02 for y in ys]
        curve = [
            point((1 - t) * p + t * grip_inset(y), y)
            for p, y in zip(plain, ys, strict=True)
        ]
        edge = [*curve, point(-3.0, ys[-1]), point(-3.0, 0.0)]
        return Face(Wire.make_polygon(edge, close=True))

    along = sorted({*blend, *(length - b for b in blend)})
    return Part(loft([section(s) for s in along], ruled=True).wrapped)


def _sight(side: int) -> Part:
    """This half of the front sight: its side view, rounded with the outline
    so that its roots are too, cut to 45-degree sides."""
    whole = Face(_wire(sample(L.OUTLINE))) + Face(_wire(sample(L.SIGHT)))
    outer = whole.faces()[0].outer_wire()
    face = Face(_round(outer, L.ROUND_CONVEX, L.ROUND_CONCAVE, True))
    x0, x1 = L.SIGHT[0][0] - L.ROUND_CONCAVE - 2.0, L.NOSE_FRONT_X
    base = -1.0
    half = L.SIGHT_HALF_TOP + L.SIGHT_TOP - base
    pts = [
        (0.0, base),
        (half, base),
        (L.SIGHT_HALF_TOP, L.SIGHT_TOP),
        (0.0, L.SIGHT_TOP),
    ]
    wedge = prism((x0, 0.0, 0.0), (0, side, 0), Z, pts, x1 - x0)
    if wedge.bounding_box().min.X < x0 - 0.1:  # its axis is the other way
        wedge = Location((x1 - x0, 0.0, 0.0)) * wedge
    return extrude(face, amount=L.HALF_W, dir=(0, side, 0)) & wedge


def _rear_notch(side: int) -> Part:
    """This half of the notch in the hammer's top."""
    ys = sorted((-side * 0.01, side * L.NOTCH_W / 2))
    x0, x1 = L.NOTCH_X
    return box(x0, x1, *ys, L.NOTCH_Z, L.SIGHT_TOP + 1.0)


def _slab(side: int) -> Part:
    """The outline extruded from the seam to the outer side, its bed edges
    chamfered, the front sight on top and the rear one cut in the hammer."""
    body = extrude(profile(), amount=L.HALF_W, dir=(0, side, 0))
    bed = body.faces().sort_by(Axis.Y)[-1 if side > 0 else 0]
    body = chamfer(bed.edges(), L.CHAMFER)
    body = body - _grip_round(side, True) - _grip_round(side, False)
    return body - _rear_notch(side) + _sight(side)


# -- the cuts both halves share --------------------------------------------------------


def board_location() -> Location:
    """The ESP32-CAM's own frame in the gun: back face at BOARD_BACK_X,
    turned 180 degrees about x so its antenna points down."""
    return Location(
        Plane(origin=(L.BOARD_BACK_X, 0, L.BOARD_CZ), x_dir=(1, 0, 0), z_dir=(0, 0, -1))
    )


def _ridges(fit: Fit) -> Part:
    """The ridges in the board's slot, along y: each rises from nothing at
    its end by the seam, so the board slides over it."""
    y0, y1 = L.RIDGE_Y
    c = fit.clearance
    parts = []
    # Each face of the slot, and the way from it to the board.
    for face, way in ((L.BOARD_BACK_X - c, 1), (L.BOARD_BACK_X + ESP32_PCB + c, -1)):
        for z in L.RIDGE_Z:
            for side in (1, -1):

                def section(y, high, face=face, way=way, z=z, side=side) -> Face:
                    wide = c + L.RIDGE_SQUEEZE
                    corners = [
                        (face - way * 0.02, side * y, z - wide),
                        (face + way * high, side * y, z),
                        (face - way * 0.02, side * y, z + wide),
                    ]
                    return Face(Wire.make_polygon(corners, close=True))

                high = c + L.RIDGE_SQUEEZE
                at = [(y0, 0.02), (y0 + L.RIDGE_LEAD, high), (y1 + c, high)]
                parts.append(loft([section(*a) for a in at], ruled=True))
    return union(parts)


def light_windows(d: float = L.LIGHT_D) -> Part:
    """The red status light's channel, half in each half, and the white flash
    light's hole through the left side."""
    (x, z), (dx, dz) = L.LIGHT_FROM, L.LIGHT_WAY
    # From just inside the bay to well past the sight's ramp.
    start = (x - 0.8 * dx, 0.0, z - 0.8 * dz)
    red = cylinder(start, (dx, 0.0, dz), d / 2, 14.0)
    fx, fz = L.FLASH_AT
    return red + cylinder((fx, 12.0, fz), Y, d / 2, L.HALF_W - 11.0)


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
        -ESP32_SD_HALF_W - c,
        ESP32_SD_HALF_W + c,
        top - ESP32_SD_LEN - c,
        sd_top + c,
    )
    front = box(
        x0,
        x0 + ESP32_PCB + 2.5 + c,
        -w + 1 - c,
        w - 1 + c,
        top - ESP32_FRONT_LEN - c,
        top - ESP32_SD_LEN + c,
    )
    # The parts at the very edges: no lip there.
    z1, z0 = (top - s for s in L.BARE_EDGE)
    front = front + box(x0, x0 + ESP32_PCB + 2.5 + c, -w - c, w + c, z0, z1)
    # Beside the card slot, from just above the first pin: open to the seam,
    # so that it prints without support and the joints slide in.
    joints = box(
        x0,
        x0 + ESP32_PCB + L.JOINT_ROOM,
        -w + 1 - c,
        w - 1 + c,
        top - ESP32_SD_LEN,
        top - ESP32_PIN1 + 1.5 + c,
    )
    s = OV2640_BODY / 2 + c
    cam_x = L.OV2640_BACK_X
    camera = box(
        cam_x - c, cam_x + OV2640_BODY_T + c, -s, s, L.LENS_Z - s, L.LENS_Z + s
    )
    fpc = box(
        x0 + ESP32_PCB, cam_x + 0.4 + c, -4.0 - c, 4.0 + c, L.LENS_Z - s - 6.5, L.LENS_Z
    )
    # The camera sits on its body's corners, round the ring its lens is in.
    ring_l = OV2640_BODY_T + OV2640_RING_L + 2 * c
    lens = cylinder(
        (cam_x, 0, L.LENS_Z), X, OV2640_LENS_D / 2 + c, L.NOSE_FRONT_X + 2 - cam_x
    ) + cylinder((cam_x, 0, L.LENS_Z), X, OV2640_RING_D / 2 + c, ring_l)
    # Through the front wall only, and wider than the view, for a camera that
    # sits a little askew: the view beyond is checked, not cut.
    view = view_frustum(
        "ov2640",
        (L.LENS_FRONT_X, 0, L.LENS_Z),
        L.NOSE_FRONT_X + 1 - L.LENS_FRONT_X,
        margin_deg=L.VIEW_SPARE_DEG,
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
    # And the small parts beside the module.
    y = L.BACK_ROOM_Y
    beside = box(x0 - L.BACK_ROOM, x0 + 0.01, -y, y, top - L.BACK_ROOM_TO, L.BAY[3] + 1)
    bx0, bx1, bw, bz0, bz1 = L.BAY
    bay = box(bx0, bx1 + 0.01, -bw, bw, bz0, bz1)
    for s in (1, -1):
        ys = sorted((s * L.STOP_Y, s * (bw + 1)))
        bay = bay - box(x0 - L.STOP_T, x0 + 1, *ys, L.STOP_Z, bz1 + 1)
    front_cuts = [sd, front, joints, camera, fpc, lens, view]
    back_cuts = [module, back_parts, beside, bay]
    return union([slot, *front_cuts, *back_cuts]) - _ridges(fit)


def _switch_pocket(fit: Fit) -> Part:
    """The 14 mm cut-out in a lip at the plate's thickness, and room behind
    it for the switch's body, pins and clips."""
    c = fit.clearance
    x = L.PLATE_X
    h = MX_CUTOUT / 2
    cutout = box(x - MX_PLATE - 0.01, x + 0.01, -h, h, L.KEY_Z - h, L.KEY_Z + h)
    r = 7.8 + c
    behind = box(
        x - MX_PLATE - MX_BELOW - MX_PINS - L.PIN_ROOM,
        x - MX_PLATE,
        -r,
        r,
        L.KEY_Z - r,
        L.SWITCH_POCKET_TOP,
    )
    return cutout + behind


def capacitor_pocket(fit: Fit) -> Part:
    """Behind the bay, across the seam: the can, and in the right half the
    way its legs take from it to the bay. The way is narrower than the can,
    which cannot follow them."""
    c = fit.clearance
    r, y0 = L.CAP_D / 2 + c, L.CAP_Y0 - c
    can = cylinder((L.CAP_X, y0, L.CAP_Z), Y, r, L.CAP_L + 2 * c)
    leg = L.CAP_LEG + 1.0
    way = box(
        L.CAP_X - 1.0,
        L.BAY[0] + 0.01,
        y0 - L.CAP_LEG_ROOM,
        0.01,
        L.CAP_Z - leg,
        L.CAP_Z + leg,
    )
    return can + way


def _plug_bay(side: int) -> Part:
    """This half's room for plugs on the header, behind the wiring bay."""
    ys = sorted((-side * 0.01, side * L.BAY[2]))
    x1 = L.BAY[0] + 0.01
    return box(L.PLUG_BAY_X, x1, *ys, L.PLUG_BAY_Z0, L.PLUG_BAY_TOP[side])


def shared_cuts(fit: Fit) -> Part:
    return (
        _board_pocket(fit)
        + _switch_pocket(fit)
        + side_pockets(fit)
        + capacitor_pocket(fit)
        + light_windows()
    )


# -- the left half's own cuts, and the right half's additions --------------------------


# The smallest circle round n equal wires lying side by side, in wire radii.
BUNDLE = {1: 1.0, 2: 2.0, 3: 1 + 2 / math.sqrt(3)}


def wire_radius(n: int) -> float:
    """The radius of a bundle of n wires."""
    return L.WIRE_D / 2 * BUNDLE[n]


def cable_radius(fit: Fit) -> float:
    """A press fit on the cable's jacket."""
    return USB_CABLE_D / 2 - fit.interference


def _grooves(fit: Fit) -> Part:
    parts = []
    for name, route in L.ROUTES.items():
        if name == "between":
            continue  # all of it is a recess in the right half
        r = wire_radius(route["wires"]) + fit.clearance
        parts.append(groove(route["path"], r, L.MIN_BEND))
    parts.append(
        groove(L.CABLE_PATH, cable_radius(fit), L.CABLE_BEND, L.CABLE_GROOVE_PAST)
    )
    return union(parts)


def side_pockets(fit: Fit) -> Part:
    """Behind each side switch's plate, across the seam: its body and pins,
    with room round them, and above them, for their wires."""
    c = fit.clearance
    r = 7.8 + c  # the housing's half-width, with the clearance
    w = r + L.SIDE_POCKET_SPARE
    y0, y1 = L.SIDE_PINS_Y - L.PIN_ROOM, L.SIDE_PLATE_Y - MX_PLATE
    return union(
        box(x - w, x + w, y0, y1, z - r, L.SIDE_POCKET_TOP_Z)
        for x, z in L.BUTTONS.values()
    )


def side_wells(fit: Fit) -> Part:
    """In the left half, from the outside in: the well the keycap travels
    in, its floor, a 45-degree slope down to the plate, and the 14 mm cut-out
    through it."""
    from build123d import Rectangle, loft

    w = L.SIDE_WELL_HALF
    h = MX_CUTOUT / 2
    plate, floor = L.SIDE_PLATE_Y, L.SIDE_WELL_Y
    wide = floor + L.SIDE_FLOOR_SLOPE  # from here out, the well's full width
    parts = []
    for x, z in L.BUTTONS.values():

        def square(y: float, half: float, x=x, z=z):
            return Plane(
                origin=(x, y, z), x_dir=(1, 0, 0), z_dir=(0, 1, 0)
            ) * Rectangle(2 * half, 2 * half)

        # The slopes, each a little into the next cut, so no faces just touch.
        near, far = L.SIDE_LEDGE_HALF, w - L.SIDE_FLOOR_SLOPE
        up = L.SIDE_FLOOR_STEP + 0.01
        parts += [
            box(x - h, x + h, plate - MX_PLATE - 0.01, plate + 0.01, z - h, z + h),
            loft([square(plate, near), square(plate + up, near + up)]),
            loft([square(floor, far), square(wide, w)]),
            box(x - w, x + w, wide - 0.01, L.HALF_W + 1.0, z - w, z + w),
        ]
    return union(parts)


def _mouths(fit: Fit) -> Part:
    """In the right half: room for a whole bundle at each pocket's mouth."""
    z = L.ROUTES["upper"]["path"][-1][1]
    parts = []
    for x0, x1, name in L.MOUTHS:
        r = wire_radius(L.ROUTES[name]["wires"]) + fit.clearance
        parts.append(box(x0, x1, -L.MOUTH_DEPTH, 0.01, z - r, z + r))
    x0, x1, z0, z1 = L.GND3_MOUTH
    parts.append(box(x0, x1, -L.GND3_DEPTH, 0.01, z0, z1))
    return union(parts)


def glue_wells() -> Part:
    """In the left half: open wells round the cable in the grip."""
    along, across, deep = L.GLUE_WELL
    axis = (math.sin(L.GRIP_LEAN), 0.0, math.cos(L.GRIP_LEAN))
    pts = [
        (-across / 2, -0.01),
        (across / 2, -0.01),
        (across / 2, deep),
        (-across / 2, deep),
    ]
    parts = []
    for z in L.GLUE_WELLS_Z:
        x = L.grip_mid_x(z)
        side = (axis[2], 0.0, -axis[0])
        well = prism((x, 0.0, z), side, Y, pts, along / 2, both=True)
        parts.append(well)
    return union(parts)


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
        - _plug_bay(1)
        - _grooves(fit)
        - side_wells(fit)
        - glue_wells()
        - _peg_holes(fit)
        - _deboss(1)
    )
    right = _slab(-1) - shared - _plug_bay(-1) - _mouths(fit) - _deboss(-1)
    right = right + _pegs(fit)
    return left, right


__all__ = ["board_location", "halves", "profile", "sample"]
