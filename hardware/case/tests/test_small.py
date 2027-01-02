"""The small gun: one fixed ESP32-CAM gun for a child's hand, two glued
halves (case-small-gun spec)."""

from __future__ import annotations

import math
from functools import cache
from itertools import pairwise

import manifold3d as m3
import pytest
from build123d import extrude

from boresight_case.config import Printer
from boresight_case.geom import box
from boresight_case.interfaces import Fit
from boresight_case.mesh import intersection_volume, to_manifold
from boresight_case.small import body, paths
from boresight_case.small import checks as S
from boresight_case.small import layout as L
from boresight_case.small.assembly import LEFT, RIGHT, build, pin_point
from boresight_case.vendor import ESP32_H, ESP32_HEADER


@cache
def gun(clearance: float = 0.25):
    return build(Printer(clearance=clearance))


@cache
def meshes(clearance: float = 0.25):
    return S.meshes(gun(clearance))


# -- 1.2 the layout, before any solid --------------------------------------------------


def test_the_layouts_own_figures_meet_the_limits():
    reach = L.KEYCAP_FACE_X - L.grip_back_x(L.KEY_Z)
    assert L.REACH[0] <= reach <= L.REACH[1]
    grip = L.GRIP_TOP_Z - L.GRIP_BOTTOM_Z
    assert L.GRIP_LENGTH[0] <= grip <= L.GRIP_LENGTH[1]
    # Round the grip: its two flats, and four times its curve.
    ys = [L.HALF_W * i / 200 for i in range(201)]
    curve = [(body.grip_inset(y), y) for y in ys]
    girth = 2 * L.GRIP_FLAT + 4 * sum(math.dist(a, b) for a, b in pairwise(curve))
    assert girth <= L.GIRTH_MAX
    pts = body.sample(L.OUTLINE)
    xs, zs = [p[0] for p in pts], [p[1] for p in pts]
    assert max(xs) - min(xs) <= L.ENVELOPE[0]
    assert max(zs) - min(zs) <= L.ENVELOPE[1]
    assert 2 * L.HALF_W <= L.ENVELOPE[2]
    back = L.grip_back_x(L.GRIP_TOP_Z)
    for x, z in L.BUTTONS.values():
        assert L.BUTTON_FORWARD[0] <= x - back <= L.BUTTON_FORWARD[1]
        assert L.BUTTON_ABOVE[0] <= z - L.GRIP_TOP_Z <= L.BUTTON_ABOVE[1]


# -- 2.1 the halves --------------------------------------------------------------------


@pytest.mark.parametrize("name", (LEFT, RIGHT))
def test_each_half_is_one_valid_solid(name):
    shape = gun().printed[name].shape
    assert shape.is_valid and len(shape.solids()) == 1


def test_each_half_fits_the_bed_and_prints_without_support():
    assert S.printing(gun()) == []


def test_each_half_lies_on_its_outer_side_seam_up():
    for name in (LEFT, RIGHT):
        o = gun().printed[name].oriented().bounding_box()
        assert o.min.Z == pytest.approx(0.0, abs=1e-6)
        assert o.max.Z == pytest.approx(
            L.HALF_W + (L.PEG_H if name == RIGHT else 0), abs=0.01
        )


def test_a_steep_overhang_is_caught():
    from boresight_case.checks import overhangs

    half = gun().printed[LEFT]
    # A slab across the trigger opening, above the seam face: its underside
    # is over air, 90 degrees from vertical and 16 mm across.
    shelf = box(-52, -18, -3, 0.0, -46, -30)
    bad = to_manifold(half.print_location() * (half.shape + shelf))
    assert overhangs(LEFT, bad) != []


# -- 2.2 the board and camera ----------------------------------------------------------


def test_nothing_interferes():
    assert S.interference(gun(), meshes()) == []


def test_the_board_cannot_move():
    assert [p for p in S.rattle(gun(), meshes()) if p.parts[0] == "ESP32-CAM"] == []


def test_the_camera_cannot_move():
    """Its hole holds it in front, and the board's card slot behind."""
    assert [p for p in S.rattle(gun(), meshes()) if p.parts[0] == "camera"] == []


@pytest.mark.parametrize("length", [39.8, 40.0, 40.5, 40.7])
def test_every_length_of_board_fits_and_is_gripped(length):
    """Boards differ by up to a millimetre, all of it at the antenna's end."""
    assert length < ESP32_H + 2 * 0.25
    ends = [L.BOARD_TOP_Z - z for z in L.RIDGE_Z]
    assert 0 < min(ends) and max(ends) + 1.5 < length


@pytest.mark.parametrize("clearance", [0.25, 0.35])
def test_the_boards_real_parts_clear_the_halves(clearance):
    """The reset button, the white light, the module's edge and the solder
    joints once stood in the plastic: none of them was in the model."""
    from boresight_case import vendor as V

    m = meshes(clearance)
    joints = m["ESP32-CAM"].bounding_box()[3] - L.BOARD_BACK_X - V.ESP32_PCB
    assert joints >= V.ESP32_JOINT
    for half in (LEFT, RIGHT):
        # The ridges squeeze the board by design; nothing else touches it.
        assert intersection_volume(m["ESP32-CAM"], m[half]) < 0.5
        assert intersection_volume(m["camera"], m[half]) < 0.01


def test_the_camera_sees_out():
    assert S.view(gun(), meshes()) == []


def test_the_lens_is_just_behind_the_nose():
    """Deep in the nose, a camera a little askew saw the hole's edge."""
    assert 0.5 <= L.NOSE_FRONT_X - L.LENS_FRONT_X <= 1.5
    assert L.VIEW_SPARE_DEG >= 15.0


def test_the_front_sight_is_a_narrow_blade():
    """Not one more ridge across the whole width, as it once was."""
    closed = [m.bounding_box() for m in _over_the_nose(0.0, 1.5)]
    assert max(b[5] for b in closed) == pytest.approx(L.SIGHT_TOP, abs=0.05)
    beside = [m.bounding_box() for m in _over_the_nose(7.0, 16.0)]
    assert max(b[5] for b in beside) <= L.SIGHT_TOP - 4.9  # its sides are 45 degrees


def _over_the_nose(y0: float, y1: float):
    """Each half's top over the nose, from y0 to y1 off the seam."""
    return [
        meshes()[LEFT] ^ to_manifold(box(-20, L.NOSE_FRONT_X, y0, y1, -3, 20)),
        meshes()[RIGHT] ^ to_manifold(box(-20, L.NOSE_FRONT_X, -y1, -y0, -3, 20)),
    ]


def test_a_part_in_the_view_is_caught():
    m = dict(meshes())
    m[LEFT] = m[LEFT] + to_manifold(
        box(L.NOSE_FRONT_X, 30, -2, 2, L.LENS_Z - 1, L.LENS_Z + 1)
    )
    assert S.view(gun(), m) != []


def test_the_outside_is_closed_but_for_its_openings():
    assert S.shell(gun(), meshes()) == []
    assert S.shell(gun(0.35), meshes(0.35)) == []


@pytest.mark.parametrize(
    ("half", "cut"),
    (
        (LEFT, (-1, 1, 12, 20, -20, -16)),  # a hole through the side
        (LEFT, (-10, 0, 12, 16.2, -24, -10)),  # 0.3 mm left of the side
        (RIGHT, (-70, -60, -6, 0, -70, -60)),  # the grip's front opened
        (LEFT, (-22, -16, 1, 5, -6, L.STRAP_Z - 0.4)),  # 0.4 mm over the capacitor
    ),
)
def test_a_hole_or_a_thin_place_in_the_outside_is_caught(half, cut):
    m = dict(meshes())
    m[half] = m[half] - to_manifold(box(*cut))
    assert [p.parts for p in S.shell(gun(), m)] == [(half,)]


# -- 2.3 the trigger -------------------------------------------------------------------


def test_the_switch_cannot_move():
    assert [
        p for p in S.rattle(gun(), meshes()) if p.parts[0] == "trigger switch"
    ] == []


def test_the_housing_bears_on_the_lip_in_both_halves():
    assert S.trigger_bears(gun(), meshes()) == []


def test_the_keycaps_travel_clears_the_body():
    assert [p for p in S.travel(gun(), meshes()) if p.parts[0] == "keycap"] == []


# -- 2.4 and 6.1 the spare buttons: MX switches in wells ----------------------------


def test_only_the_side_keycaps_tops_stand_proud_within_the_thumbs_reach():
    assert S.buttons(gun(), meshes()) == []
    for name in L.BUTTONS:
        cap = meshes()[f"keycap {name}"].bounding_box()
        # The keycap's skirt is inside the well; only its top stands out.
        assert cap[1] < L.HALF_W < cap[4]
        assert L.BUTTON_PROUD[0] <= cap[4] - L.HALF_W <= L.BUTTON_PROUD[1]
    assert S.hand(gun(), meshes())["width"] <= L.ENVELOPE[2]


def test_the_side_switches_cannot_move_and_their_keycaps_press_freely():
    assert [
        p for p in S.rattle(gun(), meshes()) if p.parts[0].startswith("button")
    ] == []
    assert S.travel(gun(), meshes()) == []


def test_a_side_keycap_that_cannot_travel_is_caught():
    m = dict(meshes())
    # Push the keycap 2 mm deeper: its travel then runs into the step.
    m["keycap A"] = m["keycap A"].translate([0, -2.0, 0])
    assert [p.parts for p in S.travel(gun(), m)] == [("keycap A",)]


def test_every_keycap_has_room_round_it_and_under_it():
    assert S.cap_room(gun(), meshes()) == []


def test_a_well_as_tight_as_the_first_ones_is_caught():
    """They were 18.5 mm wide, 0.25 mm from the cap: it touched nothing in
    the drawing, and would have jammed in the print."""
    x, z = L.BUTTONS["A"]
    y0, y1 = L.SIDE_WELL_Y, L.HALF_W
    w = L.SIDE_WELL_HALF
    ring = box(x - w, x + w, y0, y1, z - w, z + w)
    ring -= box(x - 9.25, x + 9.25, y0 - 1, y1 + 1, z - 9.25, z + 9.25)
    m = dict(meshes())
    m[LEFT] = m[LEFT] + to_manifold(ring)
    assert S.travel(gun(), m) == []
    assert [p.parts for p in S.cap_room(gun(), m)] == [("keycap A",)]


def test_a_well_with_no_room_under_the_pressed_keycap_is_caught():
    m = dict(meshes())
    m["keycap B"] = m["keycap B"].translate([0, -0.4, 0])
    assert S.travel(gun(), m) == []
    assert [p.parts for p in S.cap_room(gun(), m)] == [("keycap B",)]


@pytest.mark.parametrize("clearance", [0.25, 0.4])
def test_the_wells_leave_a_wall_to_the_wires_grooves(clearance):
    fit = Fit(clearance=clearance)
    wells, grooves = to_manifold(body.side_wells(fit)), to_manifold(body._grooves(fit))
    assert wells.min_gap(grooves, 5.0) >= 0.7


def test_a_well_too_near_the_sides_edge_is_caught(monkeypatch):
    monkeypatch.setitem(L.BUTTONS, "B", (-62.5, -11.5))
    found = S.cap_room(gun(), meshes())
    assert [p.parts for p in found] == [("button B",)]


# -- 19 printed caps in place of keycaps --------------------------------------------


def test_the_printed_caps_print_without_support_and_have_room():
    from boresight_case.small import caps

    assert S.printed_caps(gun(), meshes()) == []
    for name, shape in caps.shapes().items():
        lying = to_manifold(caps.oriented(name, shape))
        assert len(lying.decompose()) == 1


def test_the_printed_caps_go_on_the_stem_and_clear_the_housing():
    from boresight_case.small import caps
    from boresight_case.vendor import MX_ABOVE, MX_STEM_TOP, MX_TRAVEL

    # The stem's cross, at its thickest, and the hole in the housing round it.
    x0 = MX_STEM_TOP - caps.CROSS_LEN
    cross = to_manifold(box(x0, MX_STEM_TOP, -0.65, 0.65, -2.05, 2.05)) + to_manifold(
        box(x0, MX_STEM_TOP, -2.05, 2.05, -0.58, 0.58)
    )
    way_in = to_manifold(box(-1, 30, -2.75, 2.75, -3.6, 3.6))
    housing = to_manifold(box(0, MX_ABOVE, -7.8, 7.8, -7.8, 7.8)) - way_in
    for name, shape in caps.shapes().items():
        cap = to_manifold(shape)
        assert intersection_volume(cap, cross) == 0.0, name
        # Snug: the thicker arm has 0.12 mm to spare, which a print closes.
        turned = cross.scale([1, 1.12, 1.0])
        assert intersection_volume(cap, turned) > 0.0, name
        pressed = cap.translate([-MX_TRAVEL, 0, 0])
        assert intersection_volume(pressed, housing) == 0.0, name
        assert pressed.min_gap(housing, 5.0) >= 0.09, name


def test_the_printed_caps_go_into_a_box_switch_with_room_for_the_print():
    """The boss was 5.3 x 6.6 mm. A box switch has a wall round its cross and
    takes 6 x 6; the plain one's hole is 5.5 x 7.2. A print grows by 0.1 mm."""
    from boresight_case.small import caps

    x0 = caps.BOSS_X
    around = to_manifold(box(x0 - 1, caps.BODY_X - 0.1, -9, 9, -9, 9))
    for hole in ((6.0, 6.0), (5.5, 7.2)):
        up, across = (d / 2 - 0.14 for d in hole)
        wall = around - to_manifold(box(x0 - 2, 30, -up, up, -across, across))
        for name, shape in caps.shapes().items():
            assert intersection_volume(to_manifold(shape), wall) == 0.0, (name, hole)


def test_each_caps_slots_follow_its_own_stem_clearance():
    from dataclasses import replace

    from boresight_case.config import Printer
    from boresight_case.small import caps

    def volumes(p):
        return {n: s.volume for n, s in caps.shapes(p).items()}

    base = volumes(Printer())
    assert volumes(Printer(clearance=0.35)) == pytest.approx(base)
    for key, name in (
        ("button_stem_clearance", caps.SIDE_BUTTON),
        ("trigger_stem_clearance", caps.TRIGGER),
    ):
        got = volumes(Printer(**{key: 0.25}))
        assert [n for n in got if got[n] < base[n] - 1.0] == [name]
    for c in (0.0, 0.25):  # the tightest and the widest that can be set
        p = Printer(button_stem_clearance=c, trigger_stem_clearance=c)
        assert S.printed_caps(replace(gun(), printer=p), meshes()) == []


def test_the_side_button_fits_the_first_wells_too():
    """They were 18.5 mm square."""
    from boresight_case.small import caps

    assert max(caps.BUTTON) <= 18.5 - 2 * 1.2


def test_the_printed_trigger_is_within_reach():
    from boresight_case.small import caps

    shape, _ = caps.placed(caps.shapes())["keycap"]
    level = to_manifold(box(-60, 0, -1, 1, L.KEY_Z - 0.5, L.KEY_Z + 0.5))
    face = (to_manifold(shape) ^ level).bounding_box()[3]
    assert L.REACH[0] <= face - L.grip_back_x(L.KEY_Z) <= L.REACH[1]
    assert L.HOLE_FRONT_X - face >= 17.0


def test_a_printed_cap_too_big_or_hanging_is_caught():
    from boresight_case.small import caps

    shapes = caps.shapes()
    big = {
        **shapes,
        caps.SIDE_BUTTON: shapes[caps.SIDE_BUTTON] + box(12, 14, -7, 7, -9.5, 9.5),
    }
    found = {p.parts for p in S.printed_caps(gun(), meshes(), big)}
    assert {("keycap A",), ("keycap B",)} <= found
    hung = {**shapes, caps.TRIGGER: shapes[caps.TRIGGER] + box(16, 40, -3, 3, 1, 3.3)}
    found = S.printed_caps(gun(), meshes(), hung)
    assert ("printing", (caps.TRIGGER,)) in {(p.check, p.parts) for p in found}


# -- 6.3 ledges ---------------------------------------------------------------------


def test_the_housings_ledges_are_allowed_and_nothing_else():
    from boresight_case.checks import overhangs

    half = to_manifold(gun().printed[LEFT].oriented())
    # Without the ledge allowance the side switches' ledges are overhangs.
    assert overhangs(LEFT, half) != []
    assert overhangs(LEFT, half, max_ledge=L.LEDGE_MAX) == []


def test_a_three_mm_ledge_is_still_caught():
    from build123d import Box, Location

    from boresight_case.checks import overhangs

    # A 30 mm square pillar with a 3 mm ring sticking out at mid-height.
    shape = Location((0, 0, 10)) * Box(30, 30, 20) + Location((0, 0, 15)) * Box(
        36, 36, 2
    )
    assert overhangs("ring", to_manifold(shape), max_ledge=L.LEDGE_MAX) != []
    thin = Location((0, 0, 10)) * Box(30, 30, 20) + Location((0, 0, 15)) * Box(
        32, 32, 2
    )
    assert overhangs("ring", to_manifold(thin), max_ledge=L.LEDGE_MAX) == []


# -- 2.5 the pegs, the seam and the clearance ------------------------------------------


def test_the_halves_meet_on_their_pegs():
    assert S.seam(gun(), meshes()) == []


def test_a_shifted_half_is_caught():
    m = dict(meshes())
    m[RIGHT] = m[RIGHT].translate([1.0, 0, 0])
    assert S.seam(gun(), m) != []


def test_raising_the_clearance_opens_every_fit_and_every_check_passes():
    tight, loose = Fit(clearance=0.25), Fit(clearance=0.35)
    # Across each pocket, square to the parts it holds: 0.1 mm more each side.
    for cut, axis in (
        (body._board_pocket, "Y"),
        (body._switch_pocket, "Y"),
        (body.side_pockets, "X"),
        (body._peg_holes, "Z"),
        (body.capacitor_pocket, "Y"),
    ):
        a, b = cut(tight).bounding_box().size, cut(loose).bounding_box().size
        assert getattr(b, axis) - getattr(a, axis) == pytest.approx(0.2, abs=1e-3), cut
    assert S.everything(gun(0.35), meshes(0.35)) == []


# -- 3.1 to 3.3 the wires and the cable ------------------------------------------------


def test_every_wire_lies_in_its_tube():
    assert S.wires_inside(gun(), meshes()) == []


def test_every_groove_is_open_on_the_seam_face():
    for route in L.ROUTES.values():
        g = paths.groove(
            route["path"], body.wire_radius(route["wires"]) + 0.25, L.MIN_BEND
        )
        assert g.bounding_box().min.Y <= 0.0
    g = paths.groove(L.CABLE_PATH, body.cable_radius(body.Fit()), L.CABLE_BEND)
    assert g.bounding_box().min.Y <= 0.0


def test_every_channel_runs_open_into_the_room_at_its_end():
    """The cable's once stopped 0.7 mm short of the wiring bay. The ends in
    the side buttons' pockets are left out: there the wires dip into the
    right half, which the buildability check follows."""
    left = meshes()[LEFT]
    fit = Fit.of(gun().printer)
    ways = {
        n: (r["path"], body.wire_radius(r["wires"]) + fit.clearance, L.MIN_BEND)
        for n, r in L.ROUTES.items()
        if n != "between"
    }
    ways["cable"] = (L.CABLE_PATH, body.cable_radius(fit), L.CABLE_BEND)
    ends = [("upper", 0), ("lower", 0), ("lower", -1), ("gnd-3", -1), ("cable", -1)]
    for name, end in ends:
        path, r, bend = ways[name]
        line = paths.sampled(paths._extend(path, 2.0), bend, 0.25)
        line = [p for p in line if math.dist(p, path[end]) < 2.1]
        assert len(line) > 8
        for x, z in line:
            ball = m3.Manifold.sphere(r - 0.1, 32).translate([x, r, z])
            assert (ball ^ left).volume() < 0.05, (name, x, z)


def test_the_rear_notch_frames_the_front_sight():
    """The hammer hides the blade beside the notch, and not in it. Light shows
    on both sides of the blade's top, for an eye 300 mm behind the notch."""
    hammer = box(-105.0, -80.0, -20.0, 20.0, 0.0, 20.0)
    both = (meshes()[LEFT] + meshes()[RIGHT]) ^ to_manifold(hammer)
    top = both.bounding_box()[5]
    assert 0.5 <= L.SIGHT_TOP - top <= 1.5
    half = L.NOTCH_W / 2
    through = box(-105.0, -80.0, 0.05 - half, half - 0.05, L.NOTCH_Z + 0.05, 20.0)
    assert intersection_volume(both, to_manifold(through)) < 0.01
    assert top - L.NOTCH_Z >= 2.5
    away = L.SIGHT[2][1][0] - both.bounding_box()[0]  # from notch to blade
    seen = 2 * L.SIGHT_HALF_TOP * 300.0 / (300.0 + away)
    assert (L.NOTCH_W - seen) / 2 >= 1.0


def test_only_the_spec_pins_are_wired_all_at_the_camera_end():
    assert S.wiring(gun()) == []
    pins = {w.pin for w in gun().wires if w.pin}
    assert pins == {"IO13", "IO14", "IO15", "5V", "GND"}
    for row, pin in L.PINS.values():
        assert pin_point(row, pin)[2] > L.BOARD_CZ
    assert {ESP32_HEADER[r][p - 1] for r, p in L.PINS.values()} == pins


def test_no_bend_is_tighter_than_four_mm():
    assert S.bends(gun()) == []
    with pytest.raises(ValueError):
        paths.segments([(0, 0), (3, 0), (3, -3)], L.MIN_BEND)


def test_the_cable_bends_gently():
    from boresight_case.vendor import USB_CABLE_D

    assert L.CABLE_BEND >= 2.5 * USB_CABLE_D


@pytest.mark.parametrize("top", [14.6, 17.43, 18.4])
def test_low_and_tall_keycaps_fit(top):
    """Keycaps differ by 4 mm. The gun is laid out for a measured one."""
    from boresight_case.vendor import KEYCAP_TOP, MX_TRAVEL

    more = top - KEYCAP_TOP
    proud = L.SIDE_PROUD + more
    assert -1.0 <= proud <= L.BUTTON_PROUD[1]
    # Pressed, its skirt stops 1 to 2 mm from the plate, by hand on a switch:
    # still above the well's floor.
    pressed = L.SIDE_KEYCAP_Y - MX_TRAVEL
    assert pressed == pytest.approx(L.SIDE_PLATE_Y + 1.0)
    assert pressed - L.SIDE_WELL_Y >= L.CAP_ROOM_UNDER
    reach = L.KEYCAP_FACE_X + more - L.grip_back_x(L.KEY_Z)
    assert L.REACH[0] <= reach <= L.REACH[1]
    # From the cap's face to the guard ahead of it.
    guard = to_manifold(box(L.KEYCAP_FACE_X, 0, -1, 1, L.KEY_Z - 1, L.KEY_Z + 1))
    ahead = (guard ^ (meshes()[LEFT] + meshes()[RIGHT])).bounding_box()[0]
    assert ahead - (L.KEYCAP_FACE_X + more) >= 17.0


def test_the_side_switches_are_wholly_inside():
    for name in L.BUTTONS:
        y = meshes()[f"button {name}"].bounding_box()
        assert y[4] < L.HALF_W - 1.0
        assert L.HALF_W + y[1] >= 5.0  # wall and solder room to the right side


def test_a_corner_may_use_what_its_neighbour_leaves():
    """Two square corners share 20 mm: 10 mm bends fit, 11 mm ones do not. A
    slight bend beside it leaves a corner more."""
    square = [(0.0, 0.0), (40.0, 0.0), (40.0, 20.0), (80.0, 20.0)]
    assert paths.length(square, 10.0) < 100.0
    with pytest.raises(ValueError, match="too tight"):
        paths.segments(square, 11.0)
    paths.segments([(0.0, 0.0), (40.0, 0.0), (40.0, 20.0), (42.0, 40.0)], 15.0)


def test_the_cable_enters_the_grips_bottom_and_turns_back_on_itself():
    assert S.cable_path(gun(), meshes()) == []
    assert paths.total_turn(L.CABLE_PATH) >= 180.0


def test_metal_stays_clear_of_the_antenna():
    assert S.antenna(gun(), meshes()) == []


def test_a_wire_near_the_antenna_is_caught():
    m = dict(meshes())
    zone = S.antenna_solid()
    lo = zone.bounding_box()
    m["wire stray"] = to_manifold(box(lo[0] - 5, lo[0] - 4, -1, 1, lo[2], lo[5]))
    assert S.antenna(gun(), m) != []


def test_the_wiring_table_says_which_ground_pin():
    from boresight_case.small.output import csv_text, wiring_table

    rows = {r.split(" | ")[0].strip("| "): r for r in wiring_table(gun())[2:]}
    assert "GND beside IO0" in rows["GND 1"]
    for name in ("cable GND", "capacitor -"):
        assert "GND beside 5V" in rows[name]
    assert not any("GND beside U0T" in r for r in rows.values())
    assert "GND beside IO0" in csv_text(gun())


def test_a_wire_moved_to_another_pin_changes_the_table(monkeypatch):
    """The table's pin is the one the model solders to."""
    from boresight_case.small import assembly

    swapped = {**L.PINS, "trigger": L.PINS["button B"], "button B": L.PINS["trigger"]}
    monkeypatch.setattr(L, "PINS", swapped)
    pins = {w.name: w.pin for w in assembly.wires(Fit())}
    assert pins["trigger"] == "IO15" and pins["button B"] == "IO13"


def test_the_steps_give_the_cables_cores_their_lengths():
    from boresight_case.buildability.plans.small import STEPS

    cut = {w.name: w.cut for w in gun().wires}
    text = " ".join(STEPS)
    assert f"strip {cut['cable 5V']} mm of its jacket" in text
    # Both alike: the steps say nothing of cutting one shorter.
    assert cut["cable GND"] == cut["cable 5V"] and "cut the black core" not in text


# -- 7.1 the capacitor -----------------------------------------------------------------


def test_the_capacitor_cannot_move_and_a_pocket_too_long_is_caught():
    def loose(m):
        return [p for p in S.rattle(gun(), m) if p.parts[0] == "capacitor"]

    assert loose(meshes()) == []
    m = dict(meshes())
    cut = to_manifold(box(L.CAP_X - 4.2, L.CAP_X + 4.2, 0, 9, -10.9, -2.6))
    m[LEFT] = m[LEFT] - cut
    assert loose(m) != []


def test_the_capacitors_legs_reach_their_pins_and_are_not_cut_too_long():
    legs = {w.name: w for w in gun().wires if w.name.startswith("capacitor")}
    assert {n: w.pin for n, w in legs.items()} == {
        "capacitor +": "5V",
        "capacitor -": "GND",
    }
    for name, w in legs.items():
        cable = next(c for c in gun().wires if c.name == f"cable {w.pin}")
        assert w.route[-1] == cable.route[-1], name
        # The parts list asks for legs of 15 mm or more: some is left to hold.
        assert w.length + 0.5 <= 15 and w.cut <= 15, name


def test_the_capacitors_pocket_leaves_walls_round_it():
    for clearance in (0.25, 0.35):
        fit = Fit(clearance=clearance)
        pocket = to_manifold(body.capacitor_pocket(fit))
        path = L.ROUTES["upper"]["path"]
        r = body.wire_radius(L.ROUTES["upper"]["wires"]) + clearance
        groove = to_manifold(paths.groove(path, r, L.MIN_BEND))
        assert pocket.min_gap(groove, 5.0) >= 1.2
        assert L.STRAP_Z - pocket.bounding_box()[5] >= 2.0


def test_the_slots_ridges_grip_the_board_on_both_faces():
    for clearance in (0.25, 0.35):
        m = meshes(clearance)
        board = m["ESP32-CAM"]
        for half in (LEFT, RIGHT):
            at_rest = intersection_volume(board, m[half])
            assert 0.0 < at_rest < 0.5
            for by in (0.15, -0.15):  # less than the clearance
                moved = board.translate([by, 0, 0])
                assert intersection_volume(moved, m[half]) > at_rest + 0.05


def test_solid_stops_stand_behind_the_boards_upper_corners():
    for half, side in ((LEFT, 1), (RIGHT, -1)):
        y0, y1 = sorted((side * (L.STOP_Y + 0.2), side * 12.8))
        back = L.BOARD_BACK_X - 0.36
        stop = to_manifold(box(-2.9, back, y0, y1, L.STOP_Z + 0.1, L.BOARD_TOP_Z))
        assert intersection_volume(stop, meshes()[half]) > 0.98 * stop.volume()
    # Clear of the header's plastic, wherever the maker put its first pin.
    assert L.STOP_Z > L.BOARD_TOP_Z - 3.8 + 1.27 + 0.3


def test_the_white_lights_window_is_level_with_it():
    """It was once 5 mm too low, on an estimate of the light's place."""
    from boresight_case.vendor import ESP32_FLASH_LED

    x, z = L.FLASH_AT
    for length in (40.0, 40.5):  # it is placed from the board's other end
        bottom = L.BOARD_TOP_Z - length
        # By hand on a board: about 10. In published drawings: 9.5 to 10.4.
        assert z - bottom == pytest.approx(10.0, abs=0.75)
    through = to_manifold(box(x - 0.8, x + 0.8, 12.9, 17.0, z - 1, z + 1))
    assert intersection_volume(through, meshes()[LEFT]) == 0.0
    assert ESP32_FLASH_LED[1] < 0  # the 3V3 side: the gun's left


def test_the_plug_bay_leaves_walls_to_the_capacitor_and_the_trigger():
    for clearance in (0.25, 0.35):
        pocket = to_manifold(body.capacitor_pocket(Fit(clearance=clearance)))
        left = to_manifold(body._plug_bay(1))
        # The part of the pocket behind the bay's leg way: the can's own.
        assert (pocket ^ to_manifold(box(-40, 0, 0.5, 20, -20, 0))).min_gap(
            left, 5.0
        ) >= 1.2
    hole = to_manifold(box(-60, 0, -20, 20, -60, 0)) - to_manifold(
        extrude(body.profile(), amount=20, dir=(0, 1, 0))
    )
    hole = hole ^ to_manifold(box(-49, -17, 1, 19, -50, -20))
    assert left.min_gap(hole, 5.0) >= 1.2


def test_the_guide_gives_plugged_wires_enough_length():
    from pathlib import Path

    from boresight_case.vendor import DUPONT_BEND, DUPONT_LEN, ESP32_HEADER_PLASTIC

    text = (Path(__file__).parents[1] / "small-gun.md").read_text()
    assert "15 mm longer than its cut length" in " ".join(text.split())
    back = -ESP32_HEADER_PLASTIC - DUPONT_LEN - DUPONT_BEND / 2
    for wire in (w for w in gun().wires if w.name in ("trigger", "button A", "GND 1")):
        route = "lower" if wire.name == "trigger" else "upper"
        x, z = L.ROUTES[route]["path"][0]
        tip = pin_point(*L.PINS[wire.name])
        start = (x, 1.05, z)
        soldered = math.dist(start, tip)
        plugged = DUPONT_LEN + DUPONT_BEND + math.dist((back, *tip[1:]), start)
        assert plugged - soldered <= 15.0 + wire.slack / 2, wire.name


def test_the_steps_say_which_way_round_the_capacitor_goes():
    from boresight_case.buildability.plans.small import STEPS

    step = next(s for s in STEPS if "capacitor's legs" in s)
    assert "beside its stripe to GND and the other to 5V" in step
    # A cable whose colours lie would put it in backwards.
    assert step.index("red is +5 V") < step.index("capacitor's legs")


# -- 6.5 putting it together -----------------------------------------------------------


def test_the_gun_can_be_built_by_its_own_steps():
    """Its plan's checks, at the default clearance and a looser one. Their
    planted faults are in test_buildability."""
    from boresight_case.buildability import registry
    from boresight_case.buildability.plans.small import case

    for clearance in (0.25, 0.35):
        found = registry.run_all(case(Printer(clearance=clearance)))
        assert [f.text() for f in found] == []


def test_the_cables_glue_wells_are_open_and_inside_the_grip():
    assert S.cable_anchor(gun(), meshes()) == []


def test_a_closed_glue_well_is_caught():
    m = dict(meshes())
    m[LEFT] = m[LEFT] + to_manifold(body.glue_wells())
    assert S.cable_anchor(gun(), m) != []


def test_the_steps_fit_the_side_switches_before_any_solder():
    from boresight_case.buildability.plans.small import STEPS

    first = {
        word: next(i for i, s in enumerate(STEPS) if word in s)
        for word in (
            "bare side switches",
            "Solder the header",
            "multimeter",
            "Glue the seam faces",
        )
    }
    assert list(first.values()) == sorted(first.values())


# -- the hand --------------------------------------------------------------------------


def test_the_gun_fits_a_childs_hand():
    assert S.hand_limits(gun(), meshes()) == []
    sizes = S.hand(gun(), meshes())
    assert intersection_volume(meshes()[LEFT], meshes()[RIGHT]) < 1.0
    assert sizes["width"] == pytest.approx(2 * L.HALF_W + L.SIDE_PROUD, abs=0.01)


# -- 4.1 to 4.3 the parts list, the drawing and the command ----------------------------


def test_the_parts_list_buys_three_switches_and_three_keycaps():
    from collections import Counter

    have = Counter(b.key for b in gun().bought)
    assert have["mx-switch"] == 3 and have["keycap-1u"] == 3 and "tact-13" not in have


def test_the_parts_list_names_only_the_specs_parts():
    from boresight_case.small.output import csv_text, markdown

    text = markdown(gun())
    buy = {
        row.split("`")[1]
        for row in text.split("## Buy")[1].split("## Wiring")[0].splitlines()
        if row.startswith("| `")
    }
    assert buy == {
        "esp32-cam",
        "ov2640",
        "mx-switch",
        "keycap-1u",
        "usb-cable",
        "capacitor",
    }
    assert "`small-left`" in text and "`small-right`" in text
    for consumable in ("silicone wire", "glue", "tape"):
        assert consumable in text.lower()
    kinds = {line.split(",")[0] for line in csv_text(gun()).splitlines()[1:]}
    assert kinds == {"print", "buy", "wire", "consumable"}


def test_the_parts_list_has_no_fastener():
    from boresight_case.small.output import markdown

    assert S.fasteners(gun()) == []
    buy = markdown(gun()).split("## Buy")[1].split("## Wiring")[0]
    for word in ("m3", "nut", "bolt", "washer"):
        assert f"`{word}" not in buy


def test_the_wiring_table_gives_every_wires_ends_pin_and_cut_length():
    from boresight_case.small.output import wiring_table

    rows = wiring_table(gun())[2:]
    assert len(rows) == len(gun().wires) == 10
    for w, row in zip(gun().wires, rows, strict=True):
        need = w.length + w.slack
        assert w.cut % 5 == 0 and need <= w.cut < need + 5
        assert f"| {w.name} | {w.start} | {w.end} |" in row and f"{w.cut} mm" in row


def test_an_unlisted_part_fails_the_build_naming_it():
    from dataclasses import replace

    from build123d import Location

    from boresight_case.model import bought
    from boresight_case.small.assembly import SmallGunError, check_parts

    g = gun()
    extra = replace(
        g, bought=[*g.bought, bought("m3x12", Location(), "screw", "small")]
    )
    with pytest.raises(SmallGunError, match="m3x12"):
        check_parts(extra)


def test_the_drawing_names_both_halves():
    from boresight_case.small.output import exploded_svg

    text = exploded_svg(gun())
    assert text.startswith("<svg") and f">{LEFT}<" in text and f">{RIGHT}<" in text
