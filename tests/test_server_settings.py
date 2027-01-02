"""Every server option lives in the settings file; flags override it.

Resolution is tested on `resolve_settings` directly, and the wiring by
running `server.main` with uvicorn and the app stubbed out, capturing
what the server would have been started with.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest

from boresight import server
from boresight.detect import TrackerOptions
from boresight.marker_map import parse_marker_map
from boresight.settings import (
    TUNING_RANGES,
    SettingsError,
    ViewPreferences,
    resolve_settings,
)


def _write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


def test_every_table_defaults_without_a_file(tmp_path: Path) -> None:
    startup = resolve_settings(tmp_path / "none.toml", env={}).startup
    assert startup.server.port == 7331
    assert startup.server.qr is True
    assert startup.server.announce is True
    assert startup.markers.layout == "file"
    assert startup.detection.tracker() == TrackerOptions()
    assert startup.recording.seconds == 10.0


def test_the_new_tables_come_from_the_file(tmp_path: Path) -> None:
    path = _write(
        tmp_path / "config.toml",
        "[server]\nport = 9100\ntls = true\nqr = false\nannounce = false\n"
        '[markers]\nlayout = "screen:1920x1080"\n'
        "[detection]\ncoarse_min_side_px = 48\nfull_pass_every = 5\n"
        "[recording]\nseconds = 5\nmax_mb = 16\n",
    )
    startup = resolve_settings(path, env={}).startup
    assert startup.server.port == 9100
    assert startup.server.tls is True
    assert startup.server.qr is False
    assert startup.server.announce is False
    assert startup.markers.layout == "screen:1920x1080"
    assert startup.detection.tracker() == TrackerOptions(
        min_side_px=48.0, full_pass_every=5
    )
    assert (startup.recording.seconds, startup.recording.max_mb) == (5.0, 16.0)


def test_tracking_off_means_no_tracker(tmp_path: Path) -> None:
    path = _write(tmp_path / "config.toml", "[detection]\ntracked = false\n")
    assert resolve_settings(path, env={}).startup.detection.tracker() is None


def test_a_flag_overrides_a_file_boolean_either_way(tmp_path: Path) -> None:
    path = _write(
        tmp_path / "config.toml", "[server]\ntls = true\nqr = false\nannounce = false\n"
    )
    live = resolve_settings(
        path,
        env={},
        cli={"server.tls": False, "server.qr": True, "server.announce": True},
    )
    assert live.startup.server.tls is False
    assert live.startup.server.qr is True
    assert live.startup.server.announce is True


@pytest.mark.parametrize(
    ("text", "named"),
    [
        ("[server]\nport = 0\n", "port"),
        ('[server]\nport = "9100"\n', "port"),
        ('[server]\ntoken = ""\n', "token"),
        ("[detection]\nfull_pass_every = 0\n", "full_pass_every"),
        ("[recording]\nseconds = -1\n", "seconds"),
        ("[server]\nprot = 9100\n", "prot"),
        ('[server]\nannounce = "no"\n', "announce"),
    ],
)
def test_a_bad_value_in_a_new_table_is_refused(
    tmp_path: Path, text: str, named: str
) -> None:
    path = _write(tmp_path / "config.toml", text)
    with pytest.raises(SettingsError, match=named) as raised:
        resolve_settings(path, env={})
    assert str(path) in str(raised.value)


def test_a_bad_flag_is_refused_by_its_name(tmp_path: Path) -> None:
    with pytest.raises(SettingsError, match="--port"):
        resolve_settings(tmp_path / "none.toml", env={}, cli={"server.port": 70000})


def test_saving_keeps_the_files_own_server_table(tmp_path: Path) -> None:
    """A flag overriding `[server]` for one run is never written back."""
    path = _write(tmp_path / "config.toml", "[server]\nport = 9100\ntls = true\n")
    live = resolve_settings(path, env={}, cli={"server.port": 9200})
    live.save(ViewPreferences(debug=True))

    data = tomllib.loads(path.read_text())
    assert data["server"] == {"port": 9100, "tls": True}
    assert data["view"]["debug"] is True


# --- The gun's buttons ---------------------------------------------------


def _buttons(path: Path, **cli: str) -> tuple[str, str]:
    given = {f"buttons.{name}": value for name, value in cli.items()}
    buttons = resolve_settings(path, env={}, cli=given).startup.buttons
    return buttons.a, buttons.b


def test_unset_buttons_are_a_right_click_and_nothing(tmp_path: Path) -> None:
    assert _buttons(tmp_path / "none.toml") == ("right-click", "none")


def test_buttons_come_from_the_file_in_any_letter_case(tmp_path: Path) -> None:
    path = _write(tmp_path / "config.toml", '[buttons]\na = "space"\nb = "F1"\n')
    assert _buttons(path) == ("space", "f1")


def test_a_button_flag_overrides_the_file_for_one_run(tmp_path: Path) -> None:
    path = _write(tmp_path / "config.toml", '[buttons]\na = "space"\n')
    live = resolve_settings(path, env={}, cli={"buttons.a": "r"})
    assert live.startup.buttons.a == "r"
    # Saving from the phone writes back the file's own value.
    live.save(ViewPreferences(debug=True))
    assert tomllib.loads(path.read_text())["buttons"] == {"a": "space"}


def test_a_misspelled_key_is_refused_with_the_choices(tmp_path: Path) -> None:
    path = _write(tmp_path / "config.toml", '[buttons]\nb = "spcae"\n')
    with pytest.raises(SettingsError) as raised:
        resolve_settings(path, env={})
    for part in (str(path), "buttons.b", "spcae", "right-click", "none", "space"):
        assert part in str(raised.value)


def test_a_misspelled_key_in_a_flag_names_the_flag(tmp_path: Path) -> None:
    with pytest.raises(SettingsError, match="--button-a spcae"):
        _buttons(tmp_path / "none.toml", a="spcae")


def test_the_guides_settings_files_load(tmp_path: Path) -> None:
    docs = Path(__file__).parent.parent / "docs"
    examples = {
        name: [
            part.split("```")[0]
            for part in (docs / name).read_text(encoding="utf-8").split("```toml\n")[1:]
        ]
        for name in ("settings.md", "esp32-cam.md", "markers.md")
    }
    # A marker layout is another file, checked below.
    examples["markers.md"] = [e for e in examples["markers.md"] if "[view]" in e]
    assert sum("[buttons]" in e for e in examples["settings.md"]) == 2
    for name, files in examples.items():
        assert files, name
        for example in files:
            resolve_settings(_write(tmp_path / "config.toml", example), env={})


def test_the_guides_marker_layout_loads() -> None:
    guide = Path(__file__).parent.parent / "docs" / "markers.md"
    parts = guide.read_text(encoding="utf-8").split("```toml\n")[1:]
    (example,) = [p.split("```")[0] for p in parts if "[[marker]]" in p]
    assert set(parse_marker_map(tomllib.loads(example)).markers) == {0, 4}


def test_the_guides_tuning_table_has_the_real_ranges() -> None:
    guide = Path(__file__).parent.parent / "docs" / "settings.md"
    rows = re.findall(
        r"^\| `(\w+)` \| ([\d.]+) \| ([\d.]+) to ([\d.]+) \|",
        guide.read_text(encoding="utf-8"),
        re.M,
    )
    assert {n: (float(a), float(b), float(d)) for n, d, a, b in rows} == TUNING_RANGES


# --- Wiring in server.main ------------------------------------------------


@pytest.fixture
def started(monkeypatch, tmp_path: Path):
    """Run `server.main` with a settings file, capturing the start-up."""
    captured: dict = {}
    monkeypatch.setattr(
        "uvicorn.run", lambda app, **kwargs: captured.setdefault("run", kwargs)
    )
    monkeypatch.setattr(
        server, "create_app", lambda **kwargs: captured.setdefault("app", kwargs)
    )
    config = tmp_path / "config.toml"

    def start(text: str, *flags: str) -> dict:
        _write(config, text)
        server.main(["--config", str(config), *flags])
        return captured

    return start


def test_main_listens_where_the_file_says(started) -> None:
    captured = started('[server]\nhost = "127.0.0.1"\nport = 9100\n')
    assert captured["run"]["host"] == "127.0.0.1"
    assert captured["run"]["port"] == 9100


def test_a_flag_beats_the_file_in_main(started) -> None:
    captured = started("[server]\nport = 9100\n", "--port", "9200")
    assert captured["run"]["port"] == 9200


def test_main_takes_the_buttons_from_flags_and_file(started) -> None:
    captured = started('[buttons]\nb = "tab"\n', "--button-a", "f5")
    buttons = captured["app"]["settings"].startup.buttons
    assert (buttons.a, buttons.b) == ("f5", "tab")


def test_main_takes_detection_and_recording_from_the_file(started) -> None:
    captured = started(
        "[detection]\ncoarse_min_side_px = 48\n[recording]\nseconds = 5\nmax_mb = 1\n"
    )
    app = captured["app"]
    assert app["tracked_detection"] == TrackerOptions(min_side_px=48.0)
    assert app["recording"].seconds == 5.0
    assert app["recording"].max_bytes == 1024 * 1024


def test_full_frame_detection_overrides_the_file(started) -> None:
    captured = started("[detection]\ntracked = true\n", "--full-frame-detection")
    assert captured["app"]["tracked_detection"] is None


def test_the_token_can_come_from_the_file(started) -> None:
    captured = started('[server]\nhost = "0.0.0.0"\ntoken = "file-token-7a1e"\n')
    assert captured["app"]["config"].token == "file-token-7a1e"


def test_an_exposed_server_without_a_token_still_refuses(started) -> None:
    with pytest.raises(SystemExit) as raised:
        started('[server]\nhost = "0.0.0.0"\n')
    assert raised.value.code == 2


def test_a_bad_layout_in_the_file_refuses_to_start(started) -> None:
    with pytest.raises(SystemExit) as raised:
        started('[markers]\nlayout = "nonsense"\n')
    assert raised.value.code == 2
