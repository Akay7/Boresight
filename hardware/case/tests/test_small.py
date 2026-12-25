"""The small gun: one fixed ESP32-CAM gun for a child's hand, two glued
halves (case-small-gun spec)."""

from __future__ import annotations

import math
from functools import cache

import pytest

from boresight_case.config import Printer
from boresight_case.geom import box
from boresight_case.interfaces import Fit
from boresight_case.mesh import intersection_volume, to_manifold
from boresight_case.small import body, paths
from boresight_case.small import checks as S
from boresight_case.small import layout as L
from boresight_case.small.assembly import LEFT, RIGHT, build, pin_point
from boresight_case.vendor import ESP32_HEADER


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
    # Round the grip: its straight sides less the corners the chamfers cut.
    c = L.GRIP_CHAMFER
    girth = 2 * (L.GRIP_DEPTH + 2 * L.HALF_W) - 8 * c + 4 * c * math.sqrt(2)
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


def test_the_camera_sees_out():
    assert S.view(gun(), meshes()) == []


def test_a_part_in_the_view_is_caught():
    m = dict(meshes())
    m[LEFT] = m[LEFT] + to_manifold(
        box(L.NOSE_FRONT_X, 30, -2, 2, L.LENS_Z - 1, L.LENS_Z + 1)
    )
    assert S.view(gun(), m) != []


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
        (body.side_wells, "X"),
        (body._peg_holes, "Z"),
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


@pytest.mark.parametrize("name", list(L.ROUTES))
def test_a_groove_holds_all_its_wires_side_by_side(name):
    """Not just one wire drawn over another: the circle round n touching
    wires fits the groove with the clearance to spare."""
    n = L.ROUTES[name]["wires"]
    r = L.WIRE_D / 2
    # n equal circles touching each other: their centres are 2r apart.
    ring = 0.0 if n == 1 else r / math.sin(math.pi / n)
    assert body.wire_radius(n) == pytest.approx(ring + r)


def test_the_cable_bends_gently():
    from boresight_case.vendor import USB_CABLE_D

    assert L.CABLE_BEND >= 2.5 * USB_CABLE_D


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


# -- 6.5 putting it together -----------------------------------------------------------


def test_every_part_goes_in_in_the_stated_order():
    assert S.assembly_order(gun(), meshes()) == []


def test_a_side_switch_with_its_way_in_blocked_is_caught():
    x, z = L.BUTTONS["A"]
    m = dict(meshes())
    lid = to_manifold(box(x - 9, x - 6, L.HALF_W - 2, L.HALF_W, z - 9, z + 9))
    m[LEFT] = m[LEFT] + lid
    assert ("button A",) in [p.parts for p in S.assembly_order(gun(), m)]


def test_every_switch_fits_its_cut_out_with_room_for_solder():
    assert S.switch_fits(gun(), meshes()) == []


def test_a_cut_out_too_small_is_caught():
    x, z = L.BUTTONS["A"]
    y = L.SIDE_PLATE_Y
    m = dict(meshes())
    m[LEFT] = m[LEFT] + to_manifold(box(x + 6.5, x + 7.5, y - 1.5, y, z - 8, z + 8))
    assert ("button A", LEFT) in [p.parts for p in S.everything(gun(), m)]


def test_no_room_for_solder_is_caught():
    x, z = L.BUTTONS["A"]
    y = L.SIDE_PINS_Y
    m = dict(meshes())
    m[RIGHT] = m[RIGHT] + to_manifold(box(x - 8, x + 8, y - 2, y - 0.1, z - 8, z + 8))
    assert [p.parts for p in S.switch_fits(gun(), m)] == [("button A", RIGHT)]


def test_the_bundles_pass_into_the_side_switches_pockets():
    assert S.mouths(gun(), meshes()) == []


def test_a_mouth_that_pinches_its_wires_is_caught():
    m = dict(meshes())
    # The right half as it was, flat at the mouths.
    m[RIGHT] = m[RIGHT] + to_manifold(body._mouths(Fit()))
    assert {p.parts for p in S.mouths(gun(), m)} == {("upper",), ("between",)}


def test_the_cables_glue_wells_are_open_and_inside_the_grip():
    assert S.cable_anchor(gun(), meshes()) == []


def test_a_closed_glue_well_is_caught():
    m = dict(meshes())
    m[LEFT] = m[LEFT] + to_manifold(body.glue_wells())
    assert S.cable_anchor(gun(), m) != []


def test_the_steps_fit_the_side_switches_before_any_solder():
    from boresight_case.small.output import ASSEMBLY_ORDER

    first = {
        word: next(i for i, s in enumerate(ASSEMBLY_ORDER) if word in s)
        for word in (
            "bare side switches",
            "Solder the header",
            "multimeter",
            "glue the",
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
    assert len(rows) == len(gun().wires) == 8
    for w, row in zip(gun().wires, rows, strict=True):
        assert w.cut % 5 == 0 and w.length + L.SLACK <= w.cut < w.length + L.SLACK + 5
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
