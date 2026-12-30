import pytest

from boresight_case.mesh import to_manifold
from boresight_case.vendor import CONSUMABLES, VENDOR


@pytest.mark.parametrize("key", sorted(VENDOR))
def test_every_envelope_is_one_closed_solid(key):
    shape = VENDOR[key].build()
    assert shape.is_valid
    assert len(shape.solids()) == 1
    man = to_manifold(shape)
    assert man.volume() == pytest.approx(shape.volume, rel=0.02)


@pytest.mark.parametrize("key", sorted(VENDOR))
def test_every_entry_says_where_its_dimensions_came_from(key):
    part = VENDOR[key]
    assert part.source.split(":")[0] in {"datasheet", "caliper", "listing"}
    assert len(part.source.split(":", 1)[1].strip()) > 5
    assert part.spec


def test_cameras_carry_their_field_of_view():
    for key in ("ov2640", "picam-cm2", "picam-cm3"):
        dims = VENDOR[key].dims
        assert 30 < dims["vfov"] < dims["hfov"] < 90
        assert dims["lens_front"] > 0


def test_consumables_are_described():
    assert all(text for text in CONSUMABLES.values())


def test_both_boards_antennas_are_solids_the_antenna_check_can_use():
    from boresight_case.keepouts import antenna_solids

    for board, solid in antenna_solids().items():
        assert solid.is_valid and solid.volume > 20, board
    for key in ("esp32-cam", "pi-zero-2w"):
        assert VENDOR[key].metal


def test_the_esp32_cams_header_rows_name_every_pin_the_plugs_use():
    from boresight_case.vendor import esp32_plug_pins

    assert esp32_plug_pins("hub") == ("5V", "GND", "IO12", "IO13", "IO15", "IO14")
    assert esp32_plug_pins("debug") == ("IO0", "GND", "VCC", "U0R", "U0T", "GND")


def test_the_esp32_cams_pins_are_where_real_boards_have_them():
    """Pin 1 is 4.7 mm from the 5V end in the datasheet's drawing, and 3.8 to
    5.3 mm in six published footprints; it was once put at 1.35 mm."""
    from boresight_case import vendor as V

    for row in (1, -1):
        zs = [V.esp32_pin_position(row, n)[2] for n in range(1, 9)]
        assert 4.5 <= zs[0] + V.ESP32_H / 2 <= 5.3
        assert 16.9 <= V.ESP32_H / 2 - zs[-1] <= 18.5
        assert abs(zs[-1] - zs[0] - 7 * 2.54) < 1e-6
    assert 2 * V.ESP32_HEADER_ROW_Y == 22.86
