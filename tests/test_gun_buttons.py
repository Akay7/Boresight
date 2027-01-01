"""A gun's side buttons over real sockets: what each does, and letting go."""

from __future__ import annotations

import json
import logging
import threading
import time
from collections.abc import Callable
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from boresight import server
from boresight.inject import (
    CursorBackendUnavailable,
    FakeCursorBackend,
    FakeKeyboardBackend,
)
from boresight.pipeline import FrameOutcome, FrameResult
from boresight.server import FRAME_SOCKET_PATH, create_app
from boresight.settings import ButtonOptions, LiveSettings, Settings
from boresight.stream import pack_frame

VIDEO_DIR = Path(__file__).parent / "fixtures" / "synthetic_video"
_MANIFEST = json.loads((VIDEO_DIR / "manifest.json").read_text())
FRAMES = [(VIDEO_DIR / entry["file"]).read_bytes() for entry in _MANIFEST["frames"][:6]]
BLANK = cv2.imencode(".jpg", np.zeros((720, 1280, 3), np.uint8))[1].tobytes()


class _Cursor(FakeCursorBackend):
    """A fake that also records the order of moves and button events."""

    def __init__(self) -> None:
        super().__init__()
        self.events: list[tuple] = []

    def move_absolute(self, x: float, y: float) -> None:
        super().move_absolute(x, y)
        self.events.append(("move", x, y))

    def press(self) -> None:
        super().press()
        self.events.append(("press",))

    def release(self) -> None:
        super().release()
        self.events.append(("release",))

    def press_right(self) -> None:
        super().press_right()
        self.events.append(("press right",))

    def release_right(self) -> None:
        super().release_right()
        self.events.append(("release right",))

    @property
    def right_held(self) -> bool:
        return self.right_presses > self.right_releases

    @property
    def button_events(self) -> list[tuple]:
        return [event for event in self.events if event[0] != "move"]


class _Gun:
    """One socket, with its own client clock ticking 50 ms per frame."""

    def __init__(self, socket, start_ms: float = 1000.0) -> None:
        self.socket = socket
        self.client_ms = start_ms

    def send(self, message: dict) -> None:
        self.socket.send_text(json.dumps(message))

    def down(self, button: str, **extra) -> None:
        self.send({"type": "button", "button": button, "state": "down", **extra})

    def up(self, button: str) -> None:
        self.send({"type": "button", "button": button, "state": "up"})

    def trigger(self, state: str, **extra) -> None:
        self.send({"type": "trigger", "state": state, **extra})

    def frame(self, jpeg: bytes = FRAMES[0]) -> dict:
        """A frame and its report, which proves that every message sent
        before it has been acted on."""
        self.client_ms += 50.0
        self.socket.send_bytes(pack_frame(self.client_ms, jpeg))
        return self.socket.receive_json()


class _Pc:
    """A server with the given buttons, and what it did to the PC."""

    def __init__(self, a: str, b: str) -> None:
        self.cursor = _Cursor()
        self.keyboards: list[FakeKeyboardBackend] = []

        def keyboard() -> FakeKeyboardBackend:
            self.keyboards.append(FakeKeyboardBackend())
            return self.keyboards[-1]

        self.app = create_app(
            backend_factory=lambda: self.cursor,
            keyboard_factory=keyboard,
            settings=LiveSettings(Settings(buttons=ButtonOptions(a=a, b=b))),
        )

    @property
    def keyboard(self) -> FakeKeyboardBackend:
        (keyboard,) = self.keyboards
        return keyboard


@pytest.fixture
def pc():
    """Start a server with these actions; stopped when the test ends."""
    clients: list[TestClient] = []

    def start(a: str = "right-click", b: str = "none") -> tuple[_Pc, Callable]:
        made = _Pc(a, b)
        client = TestClient(made.app)
        client.__enter__()
        clients.append(client)
        return made, lambda: client.websocket_connect(FRAME_SOCKET_PATH)

    yield start
    for client in clients:
        client.__exit__(None, None, None)


def _wait_until(condition: Callable[[], bool]) -> None:
    deadline = time.monotonic() + 2.0
    while not condition() and time.monotonic() < deadline:
        time.sleep(0.01)
    assert condition()


# --- Messages and actions -------------------------------------------------


def test_a_key_goes_down_and_up_with_its_button(pc) -> None:
    computer, connect = pc(a="r")
    with connect() as socket:
        gun = _Gun(socket)
        gun.down("a")
        gun.frame()
        assert computer.keyboard.down == {"r"}
        gun.up("a")
        gun.frame()

    assert computer.keyboard.events == [("r", True), ("r", False)]
    assert computer.cursor.button_events == []


@pytest.mark.parametrize(
    "message",
    [
        {"button": "c", "state": "down"},
        {"button": "a", "state": "sideways"},
        {"button": "a"},
        {"state": "down"},
        {"button": ["a"], "state": "down"},
        {"button": "a", "state": {"down": 1}},
        {"button": "trigger", "state": "down"},
    ],
)
def test_what_cannot_be_read_is_ignored(pc, message: dict) -> None:
    computer, connect = pc(a="r", b="right-click")
    with connect() as socket:
        gun = _Gun(socket)
        gun.send({"type": "button", **message})
        report = gun.frame()

    assert report["outcome"] == "solved"
    assert report["buttons"] == {"a": 0, "b": 0}
    assert computer.keyboard.events == []
    assert computer.cursor.button_events == []


def test_a_message_cannot_choose_the_key(pc) -> None:
    computer, connect = pc(a="r")
    with connect() as socket:
        gun = _Gun(socket)
        gun.down("a", key="q", action="q")
        gun.frame()
        assert computer.keyboard.down == {"r"}


def test_a_repeated_down_and_a_stray_up_do_nothing(pc) -> None:
    computer, connect = pc(a="r", b="right-click")
    with connect() as socket:
        gun = _Gun(socket)
        for button in ("a", "b"):
            gun.up(button)
            gun.down(button)
            gun.down(button)
        report = gun.frame()
        assert report["buttons"] == {"a": 1, "b": 1}
        for button in ("a", "b"):
            gun.up(button)
            gun.up(button)
        gun.frame()

    assert computer.keyboard.events == [("r", True), ("r", False)]
    assert computer.cursor.button_events == [("press right",), ("release right",)]


def test_all_three_buttons_are_held_apart(pc) -> None:
    computer, connect = pc(a="right-click", b="space")
    with connect() as socket:
        gun = _Gun(socket)
        gun.trigger("down")
        gun.down("a")
        gun.down("b")
        gun.frame()
        assert computer.cursor.held and computer.cursor.right_held
        assert computer.keyboard.down == {"space"}

        gun.up("a")
        gun.frame()
        assert computer.cursor.held and not computer.cursor.right_held
        gun.trigger("up")
        gun.frame()
        assert not computer.cursor.held
        assert computer.keyboard.down == {"space"}


# --- Sharing an action ----------------------------------------------------


@pytest.mark.parametrize("action", ["r", "right-click"])
def test_two_guns_share_an_action(pc, action: str) -> None:
    computer, connect = pc(a=action)

    def is_down() -> bool:
        if action == "right-click":
            return computer.cursor.right_held
        return computer.keyboard.down == {action}

    with connect() as first, connect() as second:
        one, two = _Gun(first), _Gun(second, start_ms=9_000_000.0)
        one.down("a")
        one.frame()
        two.down("a")
        two.frame()
        one.up("a")
        one.frame()
        assert is_down()
        two.up("a")
        two.frame()
        assert not is_down()


def test_two_buttons_of_one_gun_share_a_key(pc) -> None:
    computer, connect = pc(a="r", b="r")
    with connect() as socket:
        gun = _Gun(socket)
        gun.down("a")
        gun.down("b")
        gun.up("a")
        report = gun.frame()
        assert computer.keyboard.down == {"r"}
        gun.up("b")
        gun.frame()

    assert report["buttons"] == {"a": 1, "b": 1}
    assert computer.keyboard.events == [("r", True), ("r", False)]


# --- Letting go -----------------------------------------------------------


def test_a_disconnect_releases_everything(pc) -> None:
    computer, connect = pc(a="r", b="right-click")
    with connect() as socket:
        gun = _Gun(socket)
        gun.down("a")
        gun.down("b")
        gun.frame()
        assert computer.keyboard.down and computer.cursor.right_held

    _wait_until(lambda: not computer.keyboard.down and not computer.cursor.right_held)


def test_a_silent_gun_lets_go_and_a_streaming_one_does_not(
    pc, monkeypatch, caplog
) -> None:
    monkeypatch.setattr(server, "HOLD_IDLE_RELEASE_S", 0.3)
    monkeypatch.setattr(server, "HOLD_CHECK_INTERVAL_S", 0.02)
    caplog.set_level(logging.WARNING, logger="boresight")
    computer, connect = pc(a="r", b="right-click")
    with connect() as socket:
        gun = _Gun(socket)
        gun.down("a")
        gun.down("b")
        until = time.monotonic() + 0.7
        while time.monotonic() < until:
            gun.frame()
            time.sleep(0.03)
        assert computer.keyboard.down == {"r"} and computer.cursor.right_held

        # Released while the socket is still open, not by the close.
        _wait_until(
            lambda: not computer.keyboard.down and not computer.cursor.right_held
        )
    assert "held a side button but went silent" in caplog.text


def test_stopping_the_server_releases_a_held_key() -> None:
    computer = _Pc("r", "none")
    with TestClient(computer.app):
        # Held by nobody's session, so only the stop itself can let go.
        computer.app.state.buttons.holds["r"].acquire(object())
        assert computer.keyboard.down == {"r"}

    assert computer.keyboard.events == [("r", True), ("r", False)]
    assert computer.keyboard.closed


# --- A right click is a shot; a key is not --------------------------------


def test_a_right_click_lands_at_its_frames_unsmoothed_aim(pc) -> None:
    computer, connect = pc()
    with connect() as socket:
        gun = _Gun(socket)
        for jpeg in FRAMES:
            report = gun.frame(jpeg)
        smoothed = computer.cursor.calls[-1]
        gun.down("a", frame_ms=gun.client_ms)
        gun.up("a")
        gun.frame(FRAMES[-1])

    events = computer.cursor.events
    pressed = events.index(("press right",))
    kind, x, y = events[pressed - 1]
    assert kind == "move"
    assert (x, y) == pytest.approx((report["x"], report["y"]), abs=1e-5)
    assert abs(smoothed[0] - x) > 0.01  # the cursor itself was elsewhere
    assert events[pressed + 1] == ("release right",)


class _BlockedPipeline:
    """Holds its first frame until told, then solves it at one point."""

    def __init__(self) -> None:
        self.entered = threading.Event()
        self.release = threading.Event()

    def session_detector(self):
        return None

    def process_frame(self, frame, *, debug: bool = False, **_) -> FrameResult:
        self.entered.set()
        self.release.wait(timeout=5.0)
        return FrameResult(outcome=FrameOutcome.SOLVED, position=(0.3, 0.7))


def test_shots_and_right_clicks_keep_their_order_and_keys_do_not_wait(pc) -> None:
    computer, connect = pc(a="right-click", b="r")
    blocked = _BlockedPipeline()
    computer.app.state.markers._pipeline = blocked
    with connect() as socket:
        gun = _Gun(socket)
        socket.send_bytes(pack_frame(2000.0, FRAMES[0]))
        assert blocked.entered.wait(timeout=5.0)
        gun.down("a", frame_ms=2000.0)
        gun.up("a")
        gun.trigger("down", frame_ms=2000.0)
        gun.trigger("up")
        gun.down("b", frame_ms=2000.0)

        # The key is down while its frame is still being processed.
        _wait_until(lambda: computer.keyboard.down == {"r"})
        assert computer.cursor.events == []
        blocked.release.set()
        socket.receive_json()

    assert computer.cursor.events == [
        ("move", 0.3, 0.7),
        ("press right",),
        ("release right",),
        ("move", 0.3, 0.7),
        ("press",),
        ("release",),
    ]


def test_a_right_click_does_not_move_a_drag(pc) -> None:
    computer, connect = pc()
    with connect() as socket:
        gun = _Gun(socket)
        for jpeg in FRAMES:
            gun.frame(jpeg)
        gun.trigger("down")
        gun.frame(FRAMES[-1])
        before = len(computer.cursor.events)
        gun.down("a", frame_ms=gun.client_ms)
        gun.frame(FRAMES[-1])

    assert computer.cursor.events[before] == ("press right",)


def test_a_right_click_takes_the_cursor_and_a_key_does_not(pc) -> None:
    computer, connect = pc(a="right-click", b="r")
    with connect() as first, connect() as second:
        one, two = _Gun(first), _Gun(second, start_ms=9_000_000.0)
        one.frame()
        two.down("b")
        assert two.frame()["cursor"] == "other"
        assert computer.keyboard.down == {"r"}
        assert one.frame()["cursor"] == "yours"

        two.down("a")
        assert two.frame()["cursor"] == "yours"
        assert computer.cursor.right_held
        assert one.frame()["cursor"] == "other"


def test_a_key_works_with_no_markers_in_view(pc) -> None:
    computer, connect = pc(b="r")
    with connect() as socket:
        gun = _Gun(socket)
        assert gun.frame(BLANK)["outcome"] != "solved"
        gun.down("b")
        gun.frame(BLANK)
        assert computer.keyboard.down == {"r"}


def test_zeroing_presses_nothing_but_still_lets_go(pc) -> None:
    computer, connect = pc(a="right-click", b="r")
    with connect() as socket:
        gun = _Gun(socket)
        gun.down("b")
        gun.frame()
        gun.send({"type": "zeroing", "action": "start"})
        assert gun.frame()["zeroing"]["active"]

        gun.up("b")
        gun.down("a")
        gun.down("b")
        report = gun.frame()

        assert computer.keyboard.events == [("r", True), ("r", False)]
        assert computer.cursor.button_events == []
        assert report["buttons"] == {"a": 0, "b": 1}
        # Not a zeroing shot either: only the trigger is.
        assert report["zeroing"]["shots"] == 0


# --- Counting, and what starts --------------------------------------------


def test_a_button_set_to_nothing_is_still_counted(pc) -> None:
    computer, connect = pc()
    with connect() as socket:
        gun = _Gun(socket)
        for _ in range(3):
            gun.down("b")
            gun.up("b")
        report = gun.frame()
        (listed,) = computer.app.state.sessions.listing(time.monotonic())

    assert report["buttons"] == listed["stats"]["buttons"] == {"a": 0, "b": 3}
    assert report["triggers"] == 0
    assert computer.cursor.button_events == []


def test_no_keyboard_is_made_unless_a_button_needs_one(pc) -> None:
    computer, _ = pc()
    assert computer.keyboards == []


def test_a_keyboard_that_cannot_open_stops_the_start() -> None:
    closed = []
    cursor = FakeCursorBackend()
    cursor.close = lambda: closed.append(True)

    def refuse():
        raise CursorBackendUnavailable("no keyboard here")

    app = create_app(
        backend_factory=lambda: cursor,
        keyboard_factory=refuse,
        settings=LiveSettings(Settings(buttons=ButtonOptions(a="r"))),
    )
    with pytest.raises(CursorBackendUnavailable, match="no keyboard here"):
        with TestClient(app):
            pass
    assert closed == [True]


def test_the_actions_are_logged_at_startup(caplog) -> None:
    caplog.set_level(logging.INFO, logger="boresight")
    with TestClient(_Pc("right-click", "space").app):
        pass
    assert "A is right-click, B is space" in caplog.text


def test_the_documented_messages_press_and_release(pc) -> None:
    protocol = Path(__file__).parent.parent / "docs" / "protocol.md"
    messages = [
        line.strip()
        for line in protocol.read_text(encoding="utf-8").splitlines()
        if line.startswith('    {"type": "button"')
    ]
    computer, connect = pc()
    with connect() as socket:
        gun = _Gun(socket, start_ms=6000.0)
        gun.frame()
        for message in messages:
            socket.send_text(message)
        gun.frame()

    assert computer.cursor.button_events == [("press right",), ("release right",)]
