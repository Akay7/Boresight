"""The program on drawn pictures: no webcam, and no window on the desktop."""

import os
from pathlib import Path

import cv2
import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication
from scene import photograph, player, room
from test_finder import GUN, LIT, seen

from boresight_balls import app as application
from boresight_balls.app import Phase, Watch, Window, draw_spots, jitter
from boresight_balls.finder import Spot

EXAMPLE = str(Path(__file__).parents[1] / "gun.toml")


@pytest.fixture(scope="module", autouse=True)
def qt():
    yield QApplication.instance() or QApplication([])


@pytest.fixture(scope="module")
def empty():
    """The player without the gun."""
    picture = room(light=0.35)
    player(picture, 850, 0.35)
    return [photograph(picture, seed=i) for i in range(4)]


@pytest.fixture(scope="module")
def played():
    return [seen((100 + 3 * i, 100, 1950), seed=i, **LIT)[0] for i in range(24)]


@pytest.fixture
def quick(monkeypatch):
    monkeypatch.setattr(Watch, "READY_S", 0.2)
    monkeypatch.setattr(Watch, "ROOM_S", 0.15)


def show(window, watch, frames, t):
    for frame in frames:
        t += 1 / 30
        view = watch.look(frame, t)
        small = cv2.resize(frame, (480, 270))
        draw_spots(small, 480 / frame.shape[1], view)
        window.on_tracked(t, view, small[:, ::-1].copy(), 4.0, 30.0)
    return t


def test_the_window_goes_from_the_empty_room_to_the_results(quick, empty, played):
    watch = Watch(GUN)
    window = Window(watch)
    window.resize(1280, 720)
    pictures = os.environ.get("KEEP_PICTURES")

    def grab(name):
        picture = window.grab()
        if pictures:
            picture.save(f"{pictures}/{name}.png")

    t = show(window, watch, empty[:2], 0.0)
    assert window._view.phase is Phase.READY
    grab("ready")
    t = show(window, watch, empty * 2, t)
    t = show(window, watch, empty, t)  # still no gun
    assert window._view.phase is Phase.LEARN
    assert "Cannot find the green, blue and magenta balls." in window._lines()
    grab("learn")
    assert "no results" in window.report()[0]

    t = show(window, watch, played * 2, t)
    assert window._view.phase is Phase.FOLLOW
    assert [ball.name for ball in window._view.balls] == list(GUN.names)
    for ball in window._view.balls:
        assert ball.found == 1
        assert ball.jitter < 0.4
    assert any(
        "green: seen in 100%" in line and "lit" in line for line in window.report()
    )

    hidden = seen(names=("green", None, "magenta"), **LIT)[0]
    t = show(window, watch, [hidden] * 3, t)
    assert "Not seen: blue." in window._lines()
    grab("follow")

    watch.restart()
    show(window, watch, empty[:1], t)
    assert window._view.phase is Phase.READY


def test_the_whole_program_on_a_video(quick, empty, played, tmp_path, capsys):
    path = tmp_path / "play.avi"
    video = cv2.VideoWriter(
        str(path), cv2.VideoWriter.fourcc(*"MJPG"), 30, (1920, 1080)
    )
    for frame in [*empty * 4, *played * 2]:
        video.write(frame)
    video.release()
    application.main([EXAMPLE, "--show-balls", "--camera", str(path)])
    out, err = capsys.readouterr()
    assert "stopped: the camera stopped" in err  # the video is over
    assert "magenta: seen in 100% of the pictures" in out


def test_a_bad_gun_or_no_mode_ends_with_the_reason(tmp_path, capsys):
    path = tmp_path / "gun.toml"
    path.write_text('balls = ["green", "blue"]')
    assert application.main([str(path), "--show-balls"]) == 1
    assert "at least three" in capsys.readouterr().err
    with pytest.raises(SystemExit):
        application.main([EXAMPLE])


def test_jitter_is_the_noise_and_not_the_movement():
    rng = np.random.default_rng(0)
    path = [
        Spot(500 + 80 * np.sin(i / 20) + e[0], 300 + 2 * i + e[1], 14, 1.0)
        for i, e in enumerate(rng.normal(0, 0.2, (150, 2)))
    ]
    assert jitter(path) == pytest.approx(0.2, rel=0.2)
    assert jitter(path[:10]) is None
    assert jitter([None if i % 2 else s for i, s in enumerate(path)]) is None
