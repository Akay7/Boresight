"""Every dimension of the small gun, in one place (gun coordinates, mm:
x forward, y left, z up; the seam between the halves is the plane y = 0).

The outline is Drifter, softened (the concept sketch in the change's
`sketches/drifter.html`), drawn as a path in the side view (x, z). Its
curves are sampled and then rounded (`body.profile`), so that no corner
is tighter than `ROUND_CONVEX`.
"""

from __future__ import annotations

import math

from boresight_case.vendor import (
    CAMERA_GAP,
    CAPACITOR,
    DUPONT_BEND,
    DUPONT_LEN,
    ESP32_FLASH_LED,
    ESP32_H,
    ESP32_HEADER_PLASTIC,
    ESP32_LENS,
    ESP32_PCB,
    ESP32_SD,
    ESP32_W,
    KEYCAP,
    KEYCAP_SKIRT,
    MX_BELOW,
    MX_CUTOUT,
    MX_PINS,
    MX_PLATE,
    OV2640_BODY_T,
    OV2640_LENS_L,
)

# -- the limits the spec sets ----------------------------------------------------------

REACH = (42.0, 50.0)  # grip's back to the keycap's face, at the finger
GRIP_LENGTH = (60.0, 70.0)
GIRTH_MAX = 100.0
ENVELOPE = (130.0, 125.0, 36.0)  # length, height, width with the side keycaps
BUTTON_FORWARD = (15.0, 40.0)  # ahead of the grip's back
BUTTON_ABOVE = (0.0, 25.0)  # above the grip's top
BUTTON_PROUD = (0.8, 3.3)
ANTENNA_CLEAR = 10.0
MIN_BEND = 4.0  # no wire bends tighter than this radius
CABLE_BEND = 11.3  # nor the cable than this: 2.5 times its 4.5 mm jacket

# -- the body --------------------------------------------------------------------------

HALF_W = ESP32_W / 2 + 3.0  # each half's thickness: the board sets it
ROUND_CONVEX = 4.0  # every outside corner of the outline is at least this round
ROUND_CONCAVE = 3.0
HOLE_ROUND = 1.5  # the trigger opening's corners
CHAMFER = 2.0  # 45 degrees, round every edge on the bed; more would meet the wells
# The grip is near an oval across: from the seam each half curves in at this
# radius until it leans 45 degrees, the most that prints without support,
# and goes on at that to a flat strip this wide on the bed.
GRIP_ROUND = 18.0
GRIP_FLAT = 6.0
GRIP_BLEND = 8.0  # along the grip, from the round back to the plain chamfer

GRIP_LEAN = math.radians(15.0)
GRIP_TOP_Z = -26.0  # where the grip meets the frame's underside
GRIP_BOTTOM_Z = -93.5
GRIP_DEPTH = 21.0  # front to back, square to its lean
GRIP_DEPTH_X = GRIP_DEPTH / math.cos(GRIP_LEAN)
BACK_AT = (-80.0, -34.0)  # a point on the grip's back line


def grip_back_x(z: float) -> float:
    """The grip's back line, leaning back as it goes down."""
    return BACK_AT[0] + math.tan(GRIP_LEAN) * (z - BACK_AT[1])


def grip_front_x(z: float) -> float:
    return grip_back_x(z) + GRIP_DEPTH_X


def grip_mid_x(z: float) -> float:
    return grip_back_x(z) + GRIP_DEPTH_X / 2


# The straight stretches of the grip's front and back lines (z ranges),
# where the grip is round; the outline's own rounding takes the rest.
GRIP_FRONT_RUN = (-60.5, -88.0)
GRIP_BACK_RUN = (-35.0, -77.0)


def _bumps(x0: float, x1: float, n: int, z: float, h: float) -> list:
    """Low vertebrae along the top, from z up: smooth bumps with no notch
    between."""
    out = []
    p = (x1 - x0) / n
    for k in range(n):
        x = x0 + k * p
        out.append(("C", (x + 0.225 * p, z), (x + 0.225 * p, h), (x + p / 2, h)))
        out.append(("C", (x + 0.775 * p, h), (x + 0.775 * p, z), (x + p, z)))
    return out


STRAP_Z = 0.6  # the gun's top: high enough for a wall over the side keycaps' wells

# The outline as a path: a start point, then ("L", p), ("Q", c, p) or
# ("C", c1, c2, p), in (x, z).
# The nose's front face, just ahead of the lens (LENS_FRONT_X): deep enough
# to keep a knock off the glass, too shallow to be in the picture.
LENS_RECESS = 1.0
NOSE_FRONT_X = (
    ESP32_PCB + ESP32_SD + CAMERA_GAP + OV2640_BODY_T + OV2640_LENS_L + LENS_RECESS
)
_N = NOSE_FRONT_X
OUTLINE = [
    (_N, -6.0),
    # nose front, and the lug under the camera like an ejector rod
    ("L", (_N, -27.0)),
    ("Q", (21.0, -27.0), (27.0, -30.5)),
    ("Q", (30.0, -34.5), (27.0, -38.5)),
    ("Q", (22.0, -40.5), (_N, -41.0)),
    ("L", (_N, -43.0)),
    ("Q", (_N, -47.0), (_N - 4.0, -47.0)),
    # the chin, curving down into the trigger guard
    ("L", (-1.5, -47.0)),
    ("Q", (-9.5, -48.0), (-11.5, -54.0)),
    ("Q", (-14.5, -58.5), (-27.5, -58.5)),
    ("L", (grip_front_x(-58.5), -58.5)),
    # the grip's front, its foot and the rounded heel
    ("L", (grip_front_x(-88.0), -88.0)),
    (
        "Q",
        (grip_front_x(GRIP_BOTTOM_Z) - 0.6, GRIP_BOTTOM_Z),
        (grip_front_x(GRIP_BOTTOM_Z) - 5.0, GRIP_BOTTOM_Z),
    ),
    ("L", (-88.0, GRIP_BOTTOM_Z)),
    ("Q", (-99.0, -95.0), (-98.0, -86.0)),
    ("Q", (-97.0, -80.0), (grip_back_x(-77.0), -77.0)),
    # the grip's back, the beavertail and the claw hammer with its knob
    ("L", (grip_back_x(-34.0), -34.0)),
    ("Q", (-74.0, -26.0), (-84.0, -16.0)),
    ("L", (-92.0, -8.0)),
    ("Q", (-98.0, -2.0), (-96.0, 5.0)),
    ("Q", (-94.0, 11.0), (-88.0, 10.0)),
    ("Q", (-85.0, 9.0), (-86.0, 4.0)),
    ("Q", (-86.5, 1.0), (-82.0, STRAP_Z)),
    # vertebrae along the top strap
    ("L", (-78.0, STRAP_Z)),
    *_bumps(-78.0, -38.0, 3, STRAP_Z, 2.6),
    ("L", (_N - 4.0, STRAP_Z)),
    ("Q", (_N, STRAP_Z), (_N, STRAP_Z - 4.0)),
    ("L", (_N, -6.0)),
]

# The front sight: a ramp up to a blade on the seam, over the nose. In the
# side view it is rounded like the outline. Seen from behind it is a narrow
# top with 45-degree sides, so each half prints it without support.
SIGHT = [
    (-21.0, STRAP_Z - 2.0),
    ("L", (-21.0, STRAP_Z)),
    ("L", (-4.0, 11.0)),
    ("L", (2.5, 11.0)),
    ("L", (5.0, STRAP_Z)),
    ("L", (5.0, STRAP_Z - 2.0)),
]
SIGHT_TOP = 11.0  # above the hammer, so a level eye sees it
SIGHT_HALF_TOP = 2.0  # half the blade's width along its top

# The rear sight: a square notch in the hammer's top, half in each half, so
# each prints it open upward. From arm's length the blade's top looks about
# 3 mm wide in it, with light on both sides.
NOTCH_W = 6.0
NOTCH_Z = 7.0  # its floor; the hammer's top is at 10.1
NOTCH_X = (-105.0, -82.0)  # through the whole hammer

# The trigger opening, inside the guard. Its back edge is the switch's
# plate: straight from the frame's underside to below the keycap.
PLATE_X = -53.1  # the plate's front face: where the switch's housing rests
HOLE_FRONT_X = -17.6  # room for a finger before the keycap; the cable is ahead
_H = HOLE_FRONT_X
HOLE = [
    (_H, -31.0),
    ("L", (_H, -42.0)),
    ("Q", (_H, -50.0), (_H - 8.0, -50.0)),
    ("L", (-44.0, -50.0)),
    ("Q", (PLATE_X, -50.0), (PLATE_X, -45.0)),
    ("L", (PLATE_X, -28.0)),
    ("Q", (PLATE_X, GRIP_TOP_Z), (PLATE_X + 2.0, GRIP_TOP_Z)),
    ("L", (_H - 4.0, GRIP_TOP_Z)),
    ("Q", (_H, GRIP_TOP_Z), (_H, -30.0)),
    ("L", (_H, -31.0)),
]

# -- the board and camera --------------------------------------------------------------

BOARD_BACK_X = 0.0
BOARD_TOP_Z = -3.5  # under the top wall
BOARD_CZ = BOARD_TOP_Z - ESP32_H / 2  # the board turned antenna-down
LENS_Z = BOARD_CZ - ESP32_LENS[1]
OV2640_BACK_X = BOARD_BACK_X + ESP32_PCB + ESP32_SD + CAMERA_GAP  # foam, card slot
LENS_FRONT_X = OV2640_BACK_X + OV2640_BODY_T + OV2640_LENS_L
VIEW_SPARE_DEG = 15.0  # the nose keeps this far out of the picture, each way
# In front of the board: room for the header pins' ends and the solder on them,
# which stand up to ESP32_JOINT out of the camera side beside the card slot.
# The board's edges keep their lips.
JOINT_ROOM = 3.0
# From here to there along the board, from its 5V end, the white light and two
# transistors stand at its very edges: no lip in front of it.
BARE_EDGE = (23.6, 32.0)
# Behind the board, small parts beside the module: from the bay down to here
# there is this much room, nearly to its edges.
BACK_ROOM, BACK_ROOM_Y, BACK_ROOM_TO = 1.4, 12.4, 33.5
# The wiring bay behind the board: the header pins and their joints. Its
# sides stop short of the board's edges, which rest on lips behind them.
BAY = (-14.0, BOARD_BACK_X, 12.95, -28.3, -2.5)  # x0, x1, half-width, z0, z1

# What holds the board still. Behind its two upper corners, above the header,
# solid stops: |y| from here out, clear of the reset button, from this z up,
# this thick. In its slot, near its upper edge and below its parts, ridges on
# both faces that squeeze it a little, so that it does not shake the camera and
# stays in an open half.
STOP_Y, STOP_Z, STOP_T = 10.4, -5.6, 3.0
RIDGE_Z = (BOARD_TOP_Z - 1.1, BOARD_TOP_Z - 36.0)
RIDGE_Y = (10.6, ESP32_W / 2)
RIDGE_SQUEEZE = 0.05  # into each face of the board
RIDGE_LEAD = 1.2  # it rises over this much, so the board slides in

# The window for the board's red status light: a round channel on the seam from
# the bay's roof back and up through the front sight's ramp, where the one who
# aims sees it. Hot glue or clear filament in it spreads the light.
LIGHT_D = 3.2
LIGHT_FROM = (-10.0, -2.5)  # at the bay's roof
LIGHT_WAY = (-1.0, 1.0)  # back and up, at 45 degrees
# And one for the white flash light on the board's front: a hole through the
# left side beside it. Today's firmware keeps that light off.
FLASH_AT = (3.4, BOARD_CZ - ESP32_FLASH_LED[2])  # x, z: level with it

# Behind the bay, room for a Dupont plug and its wire's bend on each pin the gun
# uses (PINS), for a board that is plugged in and not soldered. It is open to
# the seam in both halves. In the left one its top is lower, to leave the wall
# under the capacitor that holds it.
PLUG_BAY_X = -(ESP32_HEADER_PLASTIC + DUPONT_LEN + DUPONT_BEND + 0.25)
PLUG_BAY_Z0 = -24.7  # takes in the groove of the trigger's wire
PLUG_BAY_TOP = {+1: -12.4, -1: -4.1}  # by side: left, right

# The capacitor across the board's 5V and GND, in a pocket behind the bay:
# it lies crosswise, partly in each half, its legs toward the right one,
# where those two pins are.
CAP_D, CAP_L = CAPACITOR
CAP_X, CAP_Z = -19.5, -6.8  # its axis
CAP_Y0 = -8.0  # the end its legs leave from: near the pins, so they reach
CAP_LEG_D = 0.6  # datasheet: 0.6 mm legs on an 8 mm can
CAP_LEG = 1.75  # each leg from the axis: 3.5 mm between them
CAP_LEG_ROOM = 3.5  # beyond the can, for its legs to turn to the bay

# -- the trigger -----------------------------------------------------------------------

KEY_Z = -36.0  # the switch's and keycap's axis
KEYCAP_BASE_X = PLATE_X + KEYCAP_SKIRT
KEYCAP_FACE_X = KEYCAP_BASE_X + KEYCAP[2]
MX_CLIP = 0.6  # the switch's clips reach this far past the cut-out's edge
# Above the switch's body, behind the lip: room for its two wires to come
# over the top to its pins.
SWITCH_POCKET_TOP = -26.45
OVER_SWITCH_Z = -27.7  # the wires' height there

# -- the spare buttons ----------------------------------------------------------------

# Two more MX switches with 1u keycaps, on the left side above the grip,
# under a right thumb: A in front. Each sits in a well, so only the top of
# its keycap stands out. The plate lies right at the seam: the switch and its
# wires are all in the right half, as deep as they can go, which leaves room
# in the left one for a tall keycap and its travel.
BUTTONS = {"A": (-40.0, -12.5), "B": (-62.5, -12.5)}
SIDE_PLATE_Y = MX_PLATE  # the plate's outer face
SIDE_KEYCAP_Y = SIDE_PLATE_Y + KEYCAP_SKIRT  # the keycap's skirt, at rest
SIDE_TOP_Y = SIDE_KEYCAP_Y + KEYCAP[2]
SIDE_PROUD = SIDE_TOP_Y - HALF_W  # the keycap's top past the side
SIDE_PINS_Y = SIDE_PLATE_Y - MX_PLATE - MX_BELOW - MX_PINS  # across the seam
# Room round the keycap in its well. A cap up to 18.2 mm wide rocks on its stem
# by a few tenths, and a printed hole comes out smaller than drawn, most of all
# in its first layers, which are the well's mouth.
SIDE_CAP_ROOM = 0.9
SIDE_WELL_HALF = KEYCAP[0] / 2 + SIDE_CAP_ROOM
LEDGE_MAX = 1.5  # the housing rests on a ledge this wide at most
# From the well to the plate there are two such ledges with a 45-degree slope
# between them, each narrow enough to print without support, where one would
# be too wide. So the floor under the keycap's skirt is lower than a plain
# slope's, and the pressed keycap stays clear of it.
SIDE_LEDGE_HALF = MX_CUTOUT / 2 + LEDGE_MAX - 0.2  # the plate's, by the housing
SIDE_FLOOR_STEP = 0.5  # the well's floor is this far above the plate
SIDE_WELL_Y = SIDE_PLATE_Y + SIDE_FLOOR_STEP
# The floor's outer edge slopes too, away from the wires' grooves behind it.
SIDE_FLOOR_SLOPE = 0.6
# What `checks.cap_room` asks for round and under every keycap, pressed or not.
CAP_ROOM, CAP_ROOM_UNDER = 0.8, 0.4
PIN_ROOM = 1.5  # beyond every switch's pins, for the solder on them
SIDE_POCKET_TOP_Z = -3.5  # above the body, room for its wires
SIDE_POCKET_SPARE = 1.5  # beside the body, round each side, for wires

# -- locating pegs (right half) and their holes (left half) ----------------------------

PEGS = ((22.0, -34.0), (-90.0, -88.0), (-84.0, -8.0))
PEG_D = 3.0
PEG_H = 3.0

# -- wires -----------------------------------------------------------------------------

WIRE_D = 1.6  # 26 AWG silicone: 1.3 to 1.6 mm over its insulation
SLACK = 10.0  # added to each wire's path when cut
# The routes, as polylines in the side view; each lies in a groove in the
# left half's seam face. `wires` is how many run in it.
# From the bay to button A's pocket, between the two buttons' pockets,
# under button A to the trigger switch, and from button B's pocket down to
# the trigger switch.
ROUTES = {
    # It dips at the bay, to pass under the capacitor.
    "upper": {"path": [(-14.0, -16.5), (-25.5, -13.0), (-28.4, -13.0)], "wires": 3},
    "between": {"path": [(-49.55, -13.0), (-52.95, -13.0)], "wires": 2},
    "lower": {
        "path": [(-14.0, -23.7), (-54.3, -23.7), (PLATE_X - 4.5, -27.7)],
        "wires": 1,
    },
    "gnd-3": {"path": [(-58.5, -23.9), (PLATE_X - 7.6, -27.7)], "wires": 1},
}
# The side switches' pockets are in the right half only, so where wires go
# into one, that half has a recess for them to dip into: (x0, x1, route).
MOUTH_DEPTH = 3.8
MOUTHS = ((-31.0, -24.6, "upper"), (-53.5, -49.0, "between"))
# And one below button B's pocket, for the wire to the trigger: x0, x1, z0, z1.
GND3_MOUTH = (-59.9, -52.7, -25.7, -20.3)
GND3_DEPTH = 2.2
# Up the grip along its middle, forward through the trigger
# guard, up the chin behind the board (10.2 mm clear of the antenna) and
# into the bay's bottom.
CABLE_PATH = [
    (grip_mid_x(-98.0), -98.0),
    (grip_mid_x(-54.25), -54.25),
    (-13.4, -54.25),
    (-13.4, -33.0),
    (-12.2, -29.0),
]

# The groove goes on this far beyond the jacket's end. The path leans there, so
# less would leave a web of plastic between the groove and the bay.
CABLE_GROOVE_PAST = 2.0

# Two wells round the cable, on its straight run up the grip: hot glue in
# them locks the jacket to the left half, whatever its diameter.
GLUE_WELLS_Z = (-79.0, -67.0)
GLUE_WELL = (9.0, 9.0, 6.6)  # along the cable, across it, deep

# Which header pin each wire lands on: (row, pin), rows as in vendor.ESP32_HEADER.
PINS = {
    "trigger": (+1, 4),  # IO13
    "button A": (+1, 6),  # IO14
    "button B": (+1, 5),  # IO15
    "GND 1": (-1, 4),  # GND
    "cable 5V": (+1, 1),  # 5V
    "cable GND": (+1, 2),  # GND
    "capacitor +": (+1, 1),  # 5V
    "capacitor -": (+1, 2),  # GND
}

# -- decoration: lines cut into the outer faces ----------------------------------------

DEBOSS = 0.8  # deep; the filament changes at this height
STROKE = 1.2  # wide


def _arc(x0: float, x1: float, z: float, sag: float) -> list[tuple[float, float]]:
    n = 12
    return [
        (x0 + (x1 - x0) * i / n, z + sag * math.sin(math.pi * i / n))
        for i in range(n + 1)
    ]


def _vein(z0: float, z1: float, amp: float, shift: float) -> list[tuple[float, float]]:
    n = 16
    return [
        (
            grip_mid_x(z0 + (z1 - z0) * i / n)
            + shift
            + amp * math.sin(2.2 * math.pi * i / n),
            z0 + (z1 - z0) * i / n,
        )
        for i in range(n + 1)
    ]


STROKES = [
    # flutes on the cylinder
    *[_arc(-10.0, 6.0, z, 2.5) for z in (-14.0, -22.0, -30.0, -38.0)],
    # the veins through the grip
    _vein(-40.0, -84.0, 1.9, 0.0),
    _vein(-40.0, -84.0, -1.9, 0.0),
    # the line along the frame, and along the lug
    [(-72.0, -24.5), (-53.0, -24.5)],
    [(16.0, -33.5), (25.0, -34.5)],
]
EYES = [((-23.0, -8.0), 4.0, 2.2), ((-78.5, -9.0), 3.5, 2.0)]  # centre, rx, rz
