import subprocess
import sys

from boresight_case.cli import main


def test_help_lists_the_subcommands():
    out = subprocess.run(
        [sys.executable, "-m", "boresight_case.cli", "build", "--help"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert "--all" in out and "--out" in out and "--dry-run" in out


def test_invalid_file_exits_nonzero_with_the_validation_message(tmp_path, capsys):
    f = tmp_path / "gun.toml"
    f.write_text('[build]\nboard = "pi-zero-2w"\nbarrels = 0\n')
    assert main(["build", str(f), "--dry-run"]) == 2
    err = capsys.readouterr().err
    assert "pi-zero-2w" in err and "barrels = 0" in err


def test_dry_run_lists_the_parts_of_a_configuration(tmp_path, capsys):
    f = tmp_path / "gun.toml"
    f.write_text('[build]\nboard = "pi-zero-2w"\npower = "18650"\nbarrels = 2\n')
    assert main(["build", str(f), "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "pi-cm3_18650_bolt-mx_minimal_long" in out
    assert "sled-pi-zero-2w" in out and "camera-pi" in out and "barrel x 2" in out


def test_dry_run_all_lists_every_shipped_configuration(capsys):
    assert main(["build", "--all", "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert out.count("board ") == 103


def test_list_names_every_shipped_configuration(capsys):
    import json

    assert main(["list", "--json"]) == 0
    names = json.loads(capsys.readouterr().out)
    assert len(names) == 103 and len(set(names)) == 103
    assert "pi-cm3_18650_bolt-mx_minimal" in names
    assert "esp32-cam_18650_button-microswitch_blaster" in names
    assert "pi-cm3_aa_bolt-mx_minimal_buttons" in names


def test_build_one_shipped_configuration_by_name(capsys):
    name = "esp32-cam_aa_bolt-mx_blaster"
    assert main(["build", "--shipped", name, "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert f"{name}:" in out and "trigger-blade" in out
    assert main(["build", "--shipped", "nope", "--dry-run"]) == 2


def test_build_small_writes_the_halves_the_parts_list_and_the_drawing(tmp_path, capsys):
    from boresight_case.mesh import load_mesh_file

    f = tmp_path / "printer.toml"
    # Only [printer] is read: the rest of a gun's file is ignored.
    f.write_text('[build]\nboard = "pi-zero-2w"\n[printer]\nclearance = 0.3\n')
    assert main(["build-small", str(f), "--out", str(tmp_path)]) == 0
    out = tmp_path / "small-esp32-cam"
    for name in (
        "small-left",
        "small-right",
        "small-trigger-mx",
        "small-side-button-mx",
    ):
        for ext in (".stl", ".3mf"):
            assert (out / "parts" / f"{name}{ext}").is_file()
        lo = load_mesh_file(out / "parts" / f"{name}.stl").bounding_box()
        assert abs(lo[2]) < 0.01  # resting on the bed
    for name in ("bom.md", "bom.csv", "exploded.svg"):
        assert (out / name).is_file()
    assert "clearance 0.3 mm" in (out / "bom.md").read_text()


def test_dry_run_all_lists_the_small_gun(capsys):
    assert main(["build", "--all", "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "small-esp32-cam:" in out and "small-left" in out and "small-right" in out
    assert "coupon:" in out  # step 1 of every gun needs it


def test_check_small_runs_the_checks_of_its_shape_too(capsys, monkeypatch):
    from boresight_case.checks import Problem
    from boresight_case.small import checks

    broken = Problem("travel", ("keycap",), "its travel runs into the body")
    monkeypatch.setattr(checks, "everything", lambda gun: [broken])
    assert main(["check", "--small"]) == 1
    out = capsys.readouterr().out
    assert "1 new" in out and "travel: keycap: its travel" in out


def test_check_passes_a_clean_gun(capsys):
    assert main(["check", "--small"]) == 0
    out = capsys.readouterr().out
    assert "small-esp32-cam: no problems found" in out
    assert "Not checked:" in out and "REVIEW.md" in out


def test_check_marks_known_faults_and_fails_on_new_ones(tmp_path, capsys, monkeypatch):
    from boresight_case.buildability import known

    f = tmp_path / "gun.toml"
    f.write_text('[build]\npower = "usb"\n')
    assert main(["check", str(f)]) == 0
    out = capsys.readouterr().out
    assert "problems: 0 new" in out
    assert "step 5: hub screw 1" in out and "[known: hub-screws]" in out

    listed = known.known()
    monkeypatch.setattr(
        known, "known", lambda: tuple(k for k in listed if k.id != "hub-screws")
    )
    assert main(["check", str(f)]) == 1
    out = capsys.readouterr().out
    assert "problems: 2 new" in out and "[known: hub-screws]" not in out


def test_build_prints_the_known_faults(tmp_path, capsys):
    f = tmp_path / "gun.toml"
    f.write_text('[build]\nboard = "esp32-cam"\n')
    assert main(["build", str(f), "--out", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "DO NOT BUILD YET" in out and "[can damage hardware]" in out
    assert "the hub's board by 3 mm" in out
    assert "charging port" not in out  # another drawer's
