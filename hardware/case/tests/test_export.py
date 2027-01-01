"""The build's outputs: meshes, STEP, interface, bill of materials, drawing,
`--all` and the coupon (tasks 10.1 to 10.4)."""

import json
from collections import Counter
from functools import cache
from pathlib import Path

import pytest
from build123d import Plane
from conftest import assembly

from boresight_case import bom, catalog, cli, coupon, drawing
from boresight_case.config import Config, shipped_configurations
from boresight_case.coupon import coupon_parts, filament_grams
from boresight_case.export import build_configuration
from boresight_case.joints import through_bolts
from boresight_case.keepouts import metal_zones, zones
from boresight_case.mesh import load_mesh_file
from boresight_case.vendor import MX_CUTOUT, PI_HOLE_D

PI = Config(board="pi-zero-2w", power="18650", feedback="lra", buttons=True)
ALL = shipped_configurations()


@cache
def built(tmp_root: str) -> Path:
    return build_configuration(PI, Path(tmp_root) / PI.name)


@pytest.fixture(scope="module")
def out(tmp_path_factory) -> Path:
    return built(str(tmp_path_factory.mktemp("case")))


def test_build_holds_exactly_the_parts_the_configuration_needs(out):
    stems = {p.stem for p in (out / "parts").glob("*.stl")}
    assert stems == set(catalog.part_names(PI))
    assert {p.stem for p in (out / "parts").glob("*.3mf")} == stems
    step_stems = {p.stem for p in (out / "step").glob("*.step")}
    assert step_stems == stems | {"assembly"}
    assert not any("esp32" in s or s.startswith(("drawer-a", "nose")) for s in stems)
    assert {"feedback-lra", "button-panel", "cable-clamp", "pi-retainer"} <= stems


def test_every_mesh_lies_on_the_bed(out):
    for stl in (out / "parts").glob("*.stl"):
        lo = load_mesh_file(stl).bounding_box()[2]
        assert abs(lo) < 0.01, stl.name
    for tmf in list((out / "parts").glob("*.3mf"))[:3]:
        assert load_mesh_file(tmf).volume() > 0


def test_3mf_files_are_valid_for_slicers(out):
    """Read back with lib3mf, the 3MF consortium's own library."""
    import lib3mf

    wrapper = lib3mf.get_wrapper()
    for tmf in (out / "parts").glob("*.3mf"):
        model = wrapper.CreateModel()
        model.QueryReader("3mf").ReadFromFile(str(tmf))
        meshes = model.GetMeshObjects()
        assert meshes.MoveNext(), tmf.name
        assert meshes.GetCurrentMeshObject().IsManifoldAndOriented(), tmf.name


def test_interface_lists_every_bolt_and_zone(out):
    data = json.loads((out / "interface" / "skin-interface.json").read_text())
    assert {b["name"] for b in data["bolts"]} == {
        b.name for b in through_bolts(PI.barrels)
    }
    for b in data["bolts"]:
        assert b["flange"] == 3.0 and b["axis"] == [0.0, -1.0, 0.0]
        assert b["nut_pocket"]["side"] == "right"
    names = {(z["name"], z["applies_to"]) for z in data["keep_out_zones"]}
    assert {n for n, k in names if k == "all"} == set(zones(PI))
    assert {n for n, k in names if k == "metal"} == set(metal_zones(PI))
    assert (out / "interface" / "skin-interface.step").stat().st_size > 10_000


def test_bom_lists_every_part_with_its_count(out):
    a = assembly(PI, True)
    lines = bom.lines(a)
    printed = {ln.name: ln.count for ln in lines if ln.kind == "print"}
    assert printed == dict(catalog.part_counts(PI))
    bought = {ln.name: ln.count for ln in lines if ln.kind == "buy"}
    assert bought == dict(Counter(b.key for b in a.bought))
    text = (out / "bom.md").read_text()
    assert "PETG" in text and "trigger-blade" in text and "M3 x 50" in text
    assert "## Leads" in text
    assert (
        (out / "bom.csv").read_text().startswith("kind,part,file,count,specification")
    )


def test_an_aa_esp32_cam_gun_lists_every_bolt_and_nut_with_none_over():
    a = assembly(Config(power="aa"), True)
    bought = Counter(b.key for b in a.bought)
    assert bought["m3x50"] == bought["m3-washer"] == len(a.bolts) == 8
    assert bought["m3-nyloc"] == 8 + 1  # and the trigger's stop screw
    nuts = [b for b in a.bought if b.key == "m3-nut"]
    screws = [
        b for b in a.bought if b.key in ("m3x12", "m3-thumbscrew", "m3-thumbscrew-16")
    ]
    # Every plain nut has its screw: the trigger's, its pivot's, the
    # thumbscrew's.
    assert len(nuts) == len([s for s in screws if "stop" not in s.label])


def test_the_lra_wiring_names_its_pins():
    rows = [ln for ln in bom.lines(assembly(PI, True)) if ln.name == "feedback lead"]
    assert rows and all(f"pin {n}" in rows[0].spec for n in (1, 3, 5))


@pytest.mark.parametrize("cfg", ALL, ids=lambda c: c.name)
def test_teardown_takes_at_most_twelve_bolts_in_two_lengths(cfg):
    a = assembly(cfg, True)
    teardown = bom.teardown_bolts(a)
    assert sum(teardown.values()) <= 12
    assert set(teardown) == {"m3x50", "m3x12"}
    assert set(bom.bolts(a)) <= {"m3x50", "m3x12"}


def test_a_part_name_always_means_the_same_geometry():
    from boresight_case.export import part_signature

    seen = {}
    for cfg in ALL:
        for p in assembly(cfg, True).printed.values():
            sig = part_signature(p.oriented())
            assert seen.setdefault(p.part, sig) == sig, (p.part, cfg.name)


@pytest.fixture(scope="module")
def library(tmp_path_factory) -> Path:
    from boresight_case.export import build_library

    # One configuration of each mechanism and kit: every kind of part.
    sample = [
        Config(),
        Config(board="pi-zero-2w", power="usb", trigger="microswitch", barrels=2),
        Config(power="18650", mechanism="button", style="blaster", feedback="solenoid"),
    ]
    return build_library(sample, tmp_path_factory.mktemp("library"))


def test_library_holds_each_part_once_and_every_bom_names_only_its_files(library):
    stl = {p.name for p in (library / "parts").glob("*.stl")}
    configs = sorted((library / "configurations").iterdir())
    assert len(configs) == 3
    for d in configs:
        assert {"bom.md", "bom.csv", "exploded.svg"} <= {p.name for p in d.iterdir()}
        rows = (d / "bom.csv").read_text().splitlines()[1:]
        files = [r.split(",")[2] for r in rows if r.startswith("print,")]
        assert files and all(f.startswith("parts/") for f in files)
        assert {f.removeprefix("parts/") for f in files} <= stl, d.name
    assert (library / "interface" / "skin-interface.json").exists()
    assert not list(library.glob("*/step/assembly.step"))


@pytest.mark.parametrize("cfg", ALL[::7], ids=lambda c: c.name)
def test_exploded_view_names_every_part(cfg):
    a = assembly(cfg, True)
    svg = drawing.exploded_svg(a)
    assert svg.startswith("<svg") and "<polyline" in svg
    for name in drawing.drawn(a):
        assert f">{name}</text>" in svg, name


def test_build_all_builds_the_library_of_every_configuration(
    tmp_path, monkeypatch, capsys
):
    import boresight_case.export as export

    built = []

    def fake(configs, out, progress=None):
        built.extend(cfg.name for cfg in configs)
        return out

    monkeypatch.setattr(export, "build_library", fake)
    assert cli.main(["build", "--all", "--out", str(tmp_path)]) == 0
    assert sorted(built) == sorted(c.name for c in ALL)
    assert len(built) == 103


def test_coupon_is_small_and_prints_without_support():
    from boresight_case import checks
    from boresight_case.mesh import to_manifold

    assert filament_grams() < 10.0
    for p in coupon_parts():
        o = to_manifold(p.oriented())
        assert checks.overhangs(p.name, o) == []
        assert checks.bed_fit(p.name, o, (180, 180, 180)) == []


def test_coupon_sockets_are_all_there():
    """The MX cut-out once lay over the two loosest sockets."""
    plate = coupon.sockets()
    face = max((plate & Plane.XY.offset(0.5)).faces(), key=lambda f: f.area)
    holes = [w.bounding_box().size for w in face.inner_wires()]
    squares = sorted(round(s.X, 2) for s in holes if abs(s.X - s.Y) < 0.05)
    sockets = [round(coupon.TENON + 2 * c, 2) for c in coupon.CLEARANCES]
    assert squares == [*[3.4] * len(coupon.INTERFERENCES), *sockets, MX_CUTOUT]


def test_coupon_pegs_reach_a_tight_fit():
    """A real Pi went onto every peg when the tightest had 0.15 mm."""
    sizes = sorted(
        round(f.bounding_box().size.X, 2)
        for f in (coupon.pegs() & Plane.XY.offset(4.0)).faces()
    )
    pegs = sorted(round(PI_HOLE_D - 2 * c, 2) for c in coupon.PEG_CLEARANCES)
    assert sizes == [*pegs, coupon.TENON]
    assert pegs[-1] == PI_HOLE_D


def test_coupon_board_frames_are_the_guns_own_fits():
    """A board that fits its frame fits the gun, at any clearance."""
    from boresight_case.interfaces import Fit
    from boresight_case.joints import pi_pegs
    from boresight_case.small import body
    from boresight_case.small import layout as S

    for fit in (Fit(clearance=0.15), Fit(clearance=0.35)):
        frame = coupon.esp32_frame(fit) & Plane.XY.offset(0.8)
        holes = [w.bounding_box().size for w in frame.faces()[0].inner_wires()]
        camera, board = sorted((s.X, s.Y) for s in holes)
        pocket = body._board_pocket(fit)
        pcb = (pocket & Plane.YZ.offset(S.BOARD_BACK_X + 1.0)).bounding_box().size
        assert board == pytest.approx((pcb.Y, pcb.Z), abs=0.01)
        body_x = S.OV2640_BACK_X + 1.0  # behind the lens
        cam = (pocket & Plane.YZ.offset(body_x)).bounding_box().size
        assert camera == pytest.approx((cam.Y, cam.Y), abs=0.01)

        z = coupon.pi_frame(fit).bounding_box().max.Z - 1.0
        tips = (coupon.pi_frame(fit) & Plane.XY.offset(z)).faces()
        gun = pi_pegs()
        assert len(tips) == len(gun) == 4
        x0, z0 = (min(p.base[i] for p in gun) for i in (0, 2))
        want = sorted((p.base[0] - x0, p.base[2] - z0) for p in gun)
        ax, ay = (min(getattr(f.center(), i) for f in tips) for i in "XY")
        got = sorted((f.center().X - ax, f.center().Y - ay) for f in tips)
        for a, b in zip(got, want, strict=True):
            assert a == pytest.approx(b, abs=0.01)
        assert tips[0].bounding_box().size.X == pytest.approx(
            PI_HOLE_D - 2 * fit.clearance, abs=0.01
        )


def test_coupon_is_one_print_of_four_loose_pieces():
    from boresight_case.interfaces import Fit

    pieces = coupon.coupon_shape(Fit(clearance=0.35)).solids()
    assert len(pieces) == 4
    for i, a in enumerate(pieces):
        assert a.bounding_box().min.Z == pytest.approx(0, abs=0.001)
        for b in pieces[i + 1 :]:
            assert a.distance_to(b) >= 3.9


def test_coupon_command_writes_its_parts(tmp_path):
    assert cli.main(["coupon", "--out", str(tmp_path)]) == 0
    names = {p.name for p in (tmp_path / "coupon").iterdir()}
    prints = {f"{n}.{e}" for n in ("coupon", "stem-coupon") for e in ("stl", "3mf")}
    assert names == {*prints, "README.md"}


def test_stem_coupon_prints_without_support_in_two_loose_strips():
    from boresight_case import checks
    from boresight_case.buildability.printing import faults
    from boresight_case.mesh import to_manifold

    (p,) = coupon.stem_parts()
    o = to_manifold(p.oriented())
    assert len(o.decompose()) == 2 and abs(o.bounding_box()[2]) < 0.001
    assert checks.overhangs(p.name, o) == [] and faults(o) == []
    assert p.shape.volume * coupon.PLA_G_PER_MM3 < 10.0


def test_stem_coupon_posts_are_the_caps_own():
    """The post a user picks, and the cap built from its clearance, have the
    same outline, and print the same way up."""
    from boresight_case.config import Printer
    from boresight_case.geom import box
    from boresight_case.mesh import to_manifold
    from boresight_case.small import caps

    end, body = caps.BOSS_X, caps.BODY_X
    strips = {
        caps.SIDE_BUTTON: coupon.button_stems(),
        caps.TRIGGER: coupon.trigger_stems(),
    }
    for i, c in enumerate(coupon.STEM_CLEARANCES):
        made = caps.shapes(Printer(button_stem_clearance=c, trigger_stem_clearance=c))
        for name, strip in strips.items():
            only = to_manifold(box(end - 1, body - 0.01, -4, 4, -4, 4))
            post = to_manifold(made[name]) ^ only
            # From the switch's frame to the strip's.
            if name == caps.SIDE_BUTTON:
                top = strip.bounding_box().min.Z + body + 2.5
                post = post.rotate([0, 90, 0]).translate(
                    [i * coupon.STEM_PITCH, 0, top]
                )
            else:
                post = post.rotate([0, 0, 90])
                post = post.translate([i * coupon.STEM_PITCH, 0, caps.BLADE_W / 2])
            assert post.volume() > 10.0
            assert (post - to_manifold(strip)).volume() < 0.01, (name, c)
            b = post.bounding_box()
            near = to_manifold(box(b[0], b[3], b[1], b[4], b[2], b[5]))
            assert ((to_manifold(strip) ^ near) - post).volume() < 0.02, (name, c)
