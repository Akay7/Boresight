"""Calibrating, checking and playing, with a simulated player and no camera,
keyboard, microphone or real cursor."""

import os
import signal
from pathlib import Path

import cv2
import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from boresight_hand.shooter import Shooter as Shots
from boresight_hand.voice import BamListener
from PySide6.QtWidgets import QApplication
from scene import THREE, TV, photograph, player, room
from shooter import ASIDE, HOME, PICTURE, SCREEN_MM, Shooter
from test_finder import GUN

from boresight_balls import app as application
from boresight_balls.app import Phase, View, Watch, Window
from boresight_balls.finder import Spot
from boresight_balls.pose import Tracker
from boresight_balls.session import Phase as Step
from boresight_balls.session import Session
from boresight_balls.trigger import MILK, Node, TriggerError

EXAMPLE = str(Path(__file__).parents[1] / "gun.toml")
PREVIEW = np.zeros((270, 480, 3), np.uint8)
PICTURES = os.environ.get("KEEP_PICTURES")


@pytest.fixture(scope="module", autouse=True)
def qt():
    yield QApplication.instance() or QApplication([])


class Cursor:
    """Records what happened, in order."""

    def __init__(self):
        self.did = []

    def move_absolute(self, x, y):
        self.did.append((x, y))

    def press(self):
        self.did.append("press")

    def release(self):
        self.did.append("release")

    def idle(self):
        self.did.append("idle")

    @property
    def down(self):
        presses = [did for did in self.did if did in ("press", "release")]
        return bool(presses) and presses[-1] == "press"


class Game:
    """A player at a window that already follows the balls."""

    def __init__(self, monkeypatch, play=False, keyboard=True, listener=None):
        self.cursor = Cursor()
        self.player = Shooter(THREE, sight=4.0)
        self.tracker = Tracker(GUN, PICTURE)
        self.watch = Watch(GUN, PICTURE)
        self.watch._tracker = self.tracker
        self.session = Session(GUN, SCREEN_MM, PICTURE, check=not play)
        self.window = Window(
            self.watch,
            GUN,
            self.session,
            Shots(self.cursor),
            keyboard=keyboard,
            listener=listener,
            play=play,
        )
        self.window.resize(1280, 720)
        self.window.show()
        self.place = HOME
        self.t = 100.0
        monkeypatch.setattr(application.time, "monotonic", lambda: self.t)

    def frame(self, balls=None):
        self.t += 1 / 30
        spots, problem = {}, "Not seen: green, blue, magenta."
        if balls is not None:
            seen = self.player.see(balls)
            spots = {
                name: Spot(*seen.uv[i], seen.r[i], 1.0)
                for i, name in enumerate(GUN.names)
            }
            problem = ""
            self.tracker.pick({name: [spot] for name, spot in spots.items()})
        view = View(
            Phase.FOLLOW, spots, problem, pose=self.tracker.pose if spots else None
        )
        self.window.on_tracked(self.t, view, PREVIEW, 4.0, 30.0)

    def hold(self, target, seconds=0.7):
        balls = self.player.hold(target, self.place)
        for _ in range(round(seconds * 30)):
            self.frame(balls + self.player.rng.normal(0, 0.3, 3))

    def shoot(self):
        self.hold(self.session.target or (0.5, 0.5))
        self.window.on_pressed(self.t)
        self.window.on_released(self.t + 0.05)

    def through(self, *phases):
        for phase in phases:
            for _ in range(12):
                if self.session.phase is not phase:
                    break
                self.shoot()
            assert self.session.phase is not phase, self.session.problem

    def calibrate(self):
        self.window.on_chosen()
        self.through(Step.FIRST)
        self.place = HOME + ASIDE
        self.through(Step.MOVE, Step.SECOND)
        self.place = HOME

    def grab(self, name):
        picture = self.window.grab()
        if PICTURES:
            picture.save(f"{PICTURES}/{name}.png")


def near(point, target, mm=40):
    return np.linalg.norm((np.array(point) - target) * TV) < mm


def test_the_window_leads_through_calibration_and_both_checks(monkeypatch, capsys):
    game = Game(monkeypatch)
    game.hold((0.5, 0.5))
    assert "Press the key" in game.window._lines()[0]
    game.window.on_pressed(game.t)
    assert game.session.shots_left == 5  # nothing shoots before that
    game.grab("key")
    game.window.on_chosen()
    game.shoot()
    game.grab("calibrate")
    game.calibrate()
    game.hold((0.5, 0.5))
    game.grab("check")
    game.through(Step.CHECK)
    game.grab("aside")
    game.place = HOME + [300, 0, 0]
    game.through(Step.ASIDE, Step.CHECK_ASIDE)
    assert game.session.phase is Step.FREE
    out = capsys.readouterr().out
    assert "Aim with the dot hidden:" in out
    assert "from here: usually" in out and "after a step aside: usually" in out
    # In the test window the shots are drawn, and it stays.
    game.hold((0.3, 0.4), 1.5)
    game.window.on_pressed(game.t)
    assert near(game.window._shots[-1][1], (0.3, 0.4))
    game.grab("free")
    assert game.window.isVisible()


def test_playing_holds_and_releases_the_button(monkeypatch):
    game = Game(monkeypatch, play=True)
    game.calibrate()
    assert not game.window.isVisible()
    assert "press" not in game.cursor.did  # calibrating does not click
    game.hold((0.25, 0.6), 1.5)
    assert near(game.cursor.did[-1], (0.25, 0.6))
    game.window.on_pressed(game.t)
    game.hold((0.6, 0.6), 1.5)
    assert game.cursor.down and near(game.cursor.did[-1], (0.6, 0.6))
    game.window.on_released(game.t)
    assert not game.cursor.down


def test_losing_the_balls_lets_go_until_the_next_press(monkeypatch):
    game = Game(monkeypatch, play=True)
    game.calibrate()
    game.hold((0.5, 0.5), 1)
    game.window.on_pressed(game.t)
    for _ in range(15):
        game.frame(None)
    assert not game.cursor.down
    assert game.cursor.did[-1] == "idle"
    game.hold((0.5, 0.5), 1)
    assert not game.cursor.down
    game.window.on_released(game.t)
    game.window.on_pressed(game.t)
    assert game.cursor.down


def test_the_other_key_brings_the_window_back_to_calibrate(monkeypatch):
    game = Game(monkeypatch, play=True)
    game.calibrate()
    game.hold((0.5, 0.5), 1)
    game.window.on_pressed(game.t)
    game.window.on_again()
    assert game.window.isVisible()
    assert not game.cursor.down
    assert game.session.phase is Step.FIRST
    assert "Press the key" in game.window._lines()[0]
    game.place = HOME
    game.calibrate()
    assert not game.window.isVisible()


def test_learning_the_colours_again_stops_the_old_aim(monkeypatch):
    game = Game(monkeypatch, play=True)
    game.calibrate()
    game.hold((0.5, 0.5), 1)
    game.window.on_pressed(game.t)
    for _ in range(15):
        game.t += 1 / 30
        game.window.on_tracked(game.t, View(Phase.READY, {}), PREVIEW, 4, 30)
    assert not game.cursor.down and game.cursor.did[-1] == "idle"


def learned():
    listener = BamListener(lambda clip: np.ones(2) / np.sqrt(2))
    listener._bam = np.ones(2)
    return listener


def test_shouting_alone_calibrates_and_plays(monkeypatch):
    listener = BamListener(lambda clip: np.ones(2) / np.sqrt(2))
    game = Game(monkeypatch, play=True, keyboard=False, listener=listener)
    game.hold((0.5, 0.5))
    assert "0 of 5" in game.window._lines()[-1]
    game.window.on_fired(game.t)
    assert game.session.shots_left == 5  # still learning the word
    listener._bam = np.ones(2)
    # A shout is known 0.3 s after it began, with the gun already moving on.
    monkeypatch.setattr(game, "shoot", lambda: shout(game))
    game.window.on_chosen()
    game.calibrate()
    game.hold((0.25, 0.6), 1.5)
    began = game.t
    game.hold((0.7, 0.3), 0.3)
    game.cursor.did.clear()
    game.window.on_fired(began)
    where, what = game.cursor.did
    assert what == "press" and near(where, (0.25, 0.6))
    game.hold((0.7, 0.3), 0.3)
    assert not game.cursor.down


def shout(game):
    game.hold(game.session.target or (0.5, 0.5))
    began = game.t
    game.hold((0.5, 0.5), 0.3)
    game.window.on_fired(began)


def test_a_shout_while_the_key_is_held_changes_nothing(monkeypatch):
    game = Game(monkeypatch, play=True, listener=learned())
    game.calibrate()
    game.hold((0.5, 0.5), 1)
    game.window.on_pressed(game.t)
    before = list(game.cursor.did)
    game.window.on_fired(game.t)
    assert game.cursor.did == before
    game.window.on_released(game.t)
    game.window.on_fired(game.t)
    assert game.cursor.down


def test_a_keyboard_that_goes_away_is_reported(monkeypatch):
    game = Game(monkeypatch)
    game.window.on_connected(False)
    assert "is gone" in game.window._lines()[0]
    game.window.on_connected(True)
    assert "is gone" not in game.window._lines()[0]


@pytest.mark.parametrize(
    "asked, bam, milk, chosen",
    [
        (None, False, True, MILK),
        (None, True, True, MILK),
        (None, True, False, None),
        ("none", True, True, None),
        ("3151:ABCD", False, False, "3151:abcd"),
    ],
)
def test_which_trigger_is_used(monkeypatch, asked, bam, milk, chosen):
    nodes = [Node("/dev/input/event1", MILK, "2% Milk")] if milk else []
    checked = []
    monkeypatch.setattr(application, "list_nodes", lambda: nodes)
    monkeypatch.setattr(application, "check", lambda usb, nodes: checked.append(usb))
    assert application.choose_keyboard(asked, bam) == chosen
    assert checked == ([chosen] if chosen else [])


def test_without_any_trigger_it_says_what_to_do(monkeypatch):
    monkeypatch.setattr(application, "list_nodes", list)
    with pytest.raises(TriggerError, match="no keyboard 5342:3225"):
        application.choose_keyboard(None, False)
    with pytest.raises(TriggerError, match="add --bam"):
        application.choose_keyboard("none", False)


def test_a_screen_that_does_not_know_its_size_needs_the_width():
    screen = QApplication.primaryScreen()

    class Unknown:
        name = screen.name
        size = screen.size

        @staticmethod
        def physicalSize():
            return screen.physicalSize() * 0

    with pytest.raises(RuntimeError, match="--screen-width"):
        application.screen_size(Unknown, None)
    width, height = application.screen_size(Unknown, 1210)
    assert width == 1210
    assert height == pytest.approx(
        1210 * screen.size().height() / screen.size().width()
    )


class FakeKeys:
    """Pressed by the test, at known pictures of the video."""

    made = None

    def __init__(self, usb, **callbacks):
        FakeKeys.made = self
        self.usb, self.say, self.stopped = usb, callbacks, False

    def start(self): ...

    def stop(self):
        self.stopped = True


@pytest.mark.parametrize("ending", ["the webcam stops", "ctrl+c"])
def test_the_whole_program_plays_on_drawn_pictures(
    monkeypatch, tmp_path, capsys, ending
):
    """From the empty room to a held shot, through the real finder and window.
    The program ends with the key down."""
    video, script, held = drawn_play(tmp_path)
    cursor, count, down = Cursor(), [0], []
    monkeypatch.setattr(Watch, "READY_S", 0.2)
    monkeypatch.setattr(Watch, "ROOM_S", 0.2)
    monkeypatch.setattr(Session, "STEADY_S", 0.25)
    monkeypatch.setattr(application, "default_cursor_backend", lambda: cursor)
    monkeypatch.setattr(application, "show_on", lambda *_: None)
    monkeypatch.setattr(application, "choose_keyboard", lambda *_: MILK)
    monkeypatch.setattr(application, "Keys", FakeKeys)
    tracked = Window.on_tracked

    def on_tracked(window, t, view, *rest):
        tracked(window, t, view, *rest)
        count[0] += 1
        if (say := script.get(count[0])) is not None:
            keys = FakeKeys.made.say
            keys["chosen"]() if say == "chosen" else keys[say](t)
        if count[0] == held + 12:
            down.append(cursor.down)
            if ending == "ctrl+c":
                signal.raise_signal(signal.SIGINT)

    monkeypatch.setattr(Window, "on_tracked", on_tracked)
    result = application.main(
        [EXAMPLE, "--play", "--camera", str(video), "--screen-width", str(TV[0])]
    )
    out = capsys.readouterr().out
    assert result == (0 if ending == "ctrl+c" else 1)
    assert "Playing." in out
    assert down == [True]
    assert near([d for d in cursor.did if isinstance(d, tuple)][-1], (0.3, 0.6), 60)
    assert cursor.did.count("press") == 1
    assert not cursor.down
    assert FakeKeys.made.stopped


_DRAWN = {}


def drawn_play(tmp_path):
    """A video of a whole calibration, and when its player does what."""
    if _DRAWN:
        return _DRAWN["play"]
    from boresight_hand.aim import CALIBRATION_TARGETS

    background = room(light=0.35)
    gamer = Shooter(THREE, 3, sight=0.0)
    # Shares of the screen that Qt offers here, which is no 16:9 TV.
    pixels = QApplication.primaryScreen().size()
    height = TV[0] * pixels.height() / pixels.width()
    path = tmp_path / "play.avi"
    video = cv2.VideoWriter(str(path), cv2.VideoWriter.fourcc(*"MJPG"), 30, PICTURE)
    count, script = 0, {}

    def show(frames, times):
        nonlocal count
        for _ in range(times):
            for frame in frames:
                video.write(frame)
                count += 1

    def hold(target, place, pictures=3):
        drawn = []
        flat = (target[0], 0.5 + (target[1] - 0.5) * height / TV[1])
        balls = gamer.hold(flat, place)
        for i in range(pictures):
            scene = background.copy()
            player(scene, 900 + place[0] * 0.6, 0.35)
            centres, radii = gamer.webcam.sees(balls + gamer.rng.normal(0, 0.3, 3))
            drawn.append(
                photograph(scene, centres, radii, GUN.names, light=0.35, seed=i)
            )
        return drawn

    empty = background.copy()
    player(empty, 960, 0.35)
    show([photograph(empty, seed=i) for i in range(3)], 6)
    show(hold((0.5, 0.5), HOME), 9)
    script[count] = "chosen"
    for place in (HOME, HOME + ASIDE):
        for target in CALIBRATION_TARGETS:
            show(hold(target, place), 4)
            script[count] = "pressed"
        if place is HOME:
            show(hold((0.5, 0.5), HOME + ASIDE), 4)
            script[count] = "pressed"
    show(hold((0.3, 0.6), HOME), 10)
    script[count] = "pressed"
    held = count
    show(hold((0.3, 0.6), HOME), 7)
    video.release()
    _DRAWN["play"] = path, script, held
    return _DRAWN["play"]
