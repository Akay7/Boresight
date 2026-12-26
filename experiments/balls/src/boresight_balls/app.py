"""Aim at the screen with a gun that carries coloured balls.

Learn the balls' colours, calibrate by shooting at targets from two places,
and measure the aim. With --play the window then goes away, and the gun moves
the real cursor. With --show-balls it only shows how well the webcam sees the
balls, which is the first thing to try.
"""

from __future__ import annotations

import argparse
import math
import signal
import sys
import time
from collections import deque
from dataclasses import dataclass, field, replace
from enum import Enum
from pathlib import Path

import cv2
import numpy as np
from boresight.inject import CursorBackendUnavailable, default_cursor_backend
from boresight_hand.backend import BackendError, LocalModels
from boresight_hand.desktop import (
    Ears,
    NoCursor,
    Worker,
    find_camera,
    open_camera,
    show_on,
)
from boresight_hand.microphone import MicrophoneError
from boresight_hand.models import model_path
from boresight_hand.shooter import Shooter
from boresight_hand.voice import BamListener, SpeechEmbedding
from PySide6.QtCore import QObject, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen
from PySide6.QtWidgets import QApplication, QWidget

from boresight_balls.calibration import Point, Rig
from boresight_balls.camera import Controls, SteadyPicture
from boresight_balls.finder import Finder, Learner, Spot
from boresight_balls.gun import Gun, GunError, read_gun
from boresight_balls.pose import Pose, Seen, Tracker
from boresight_balls.session import Phase as Step
from boresight_balls.session import Session
from boresight_balls.trigger import MILK, Keys, TriggerError, check, list_nodes

MARK_S = 1.5  # how long a shot stays on the window


class Phase(Enum):
    READY = "ready"  # time to get into place
    ROOM = "room"  # the picture without the gun
    LEARN = "learn"
    FOLLOW = "follow"


@dataclass(frozen=True)
class Ball:
    """How well one ball has been seen lately."""

    name: str
    found: float  # share of the pictures, 0 to 1
    jitter: float | None  # px, None before there is enough to tell
    radius: float | None  # px


@dataclass(frozen=True)
class View:
    """What there is to say about one picture."""

    phase: Phase
    spots: dict[str, Spot]
    problem: str = ""
    wait: float = 0.0  # seconds until the next phase
    balls: list[Ball] = field(default_factory=list)
    pose: Pose | None = None
    width: int = 1920  # of the picture, px


class Watch:
    """Goes from the empty room to following the gun, a picture at a time.

    `look` runs on the camera's thread. The others may come from another.
    """

    READY_S = 5.0
    ROOM_S = 1.0
    RECENT = 150  # pictures the numbers are made from

    def __init__(self, gun: Gun, size: tuple[int, int]) -> None:
        self._gun = gun
        self._again = True
        self._tracker = Tracker(gun, size)
        self.colours = []

    def restart(self) -> None:
        """Learn the room and the colours again."""
        self._again = True

    def use(self, rig: Rig | None) -> None:
        """Follow the gun as calibrated, or as measured."""
        if rig is None:
            self._tracker.forget()
        else:
            self._tracker.use(rig.shape, rig.optics)

    def look(self, frame: np.ndarray, t: float) -> View:
        return replace(self._look(frame, t), width=frame.shape[1])

    def _look(self, frame: np.ndarray, t: float) -> View:
        if self._again:
            self._again = False
            self._start = t
            self._learner = Learner(self._gun)
            self._rooms = 0
            self._finder: Finder | None = None
            self._recent: deque[dict[str, Spot]] = deque(maxlen=self.RECENT)
        since = t - self._start
        if since < self.READY_S:
            return View(Phase.READY, {}, wait=self.READY_S - since)
        if since < self.READY_S + self.ROOM_S or not self._rooms:
            self._learner.add_room(frame)
            self._rooms += 1
            return View(Phase.ROOM, {})
        if self._finder is None:
            self._learner.look(frame)
            if (colours := self._learner.colours) is not None:
                self.colours = colours
                self._finder = Finder(
                    self._gun, colours, self._learner.room(), self._tracker.pick
                )
            return View(Phase.LEARN, self._learner.spots, self._learner.problem)
        spots = self._finder.follow(frame)
        self._recent.append(spots)
        pose = self._tracker.pose
        missing = [name for name in self._gun.names if name not in spots]
        problem = ""
        if missing:
            problem = f"Not seen: {', '.join(missing)}."
        elif pose is None:
            problem = "The balls do not fit the distances in the gun's file."
        return View(Phase.FOLLOW, spots, problem, balls=self._balls(), pose=pose)

    def _balls(self) -> list[Ball]:
        balls = []
        for name in self._gun.names:
            path = [spots.get(name) for spots in self._recent]
            there = [spot for spot in path if spot is not None]
            balls.append(
                Ball(
                    name,
                    len(there) / len(path),
                    jitter(path),
                    float(np.median([s.r for s in there])) if there else None,
                )
            )
        return balls


def jitter(path: list[Spot | None]) -> float | None:
    """How much a centre shakes from picture to picture, in px each way.

    A hand moves smoothly, so half way between its neighbours is where a
    centre should be. The rest is noise: its own, and half of theirs.
    """
    off = [
        (value(a) + value(c)) / 2 - value(b)
        for a, b, c in zip(path, path[1:], path[2:], strict=False)
        if a is not None and b is not None and c is not None
        for value in (lambda spot: spot.x, lambda spot: spot.y)
    ]
    if len(off) < 40:
        return None
    # The median leaves out the odd jerk of the hand.
    return float(1.4826 * np.median(np.abs(off)) / np.sqrt(1.5))


def draw_spots(small: np.ndarray, scale: float, view: View) -> None:
    for spot in view.spots.values():
        centre = (round(spot.x * scale), round(spot.y * scale))
        cv2.circle(small, centre, round(spot.r * scale) + 3, (255, 255, 255), 1)


class Hand(QObject):
    """The keyboard's news, brought to the window's thread."""

    chosen = Signal()
    pressed = Signal(float)
    released = Signal(float)
    again = Signal()
    connected = Signal(bool)


class Window(QWidget):
    """Shows what to do. Without a session it only shows the balls."""

    def __init__(
        self,
        watch: Watch,
        gun: Gun,
        session: Session | None = None,
        shooter: Shooter | None = None,
        *,
        keyboard: bool = False,
        listener: BamListener | None = None,
        play: bool = False,
    ) -> None:
        super().__init__()
        self.setWindowTitle("Boresight ball gun")
        self._watch = watch
        self._gun = gun
        self._session = session
        self._shooter = shooter
        self._key_wanted = keyboard
        self._keyboard_gone = False
        self._listener = listener
        self._play = play
        self._shots: list[tuple[float, Point]] = []
        self._rig: Rig | None = None
        self._view = View(Phase.READY, {}, wait=Watch.READY_S)
        self._preview: QImage | None = None
        self._status = "Starting the camera"
        if session is not None:
            self.setCursor(Qt.CursorShape.BlankCursor)

    # From the camera

    def on_tracked(self, t, view: View, preview, ms, fps) -> None:
        self._view = view
        self._status = f"{fps:.0f} fps · {ms:.0f} ms a picture"
        if self._session is not None:
            aim = None
            if self._ready:
                seen = Seen.of(self._gun, view.spots)
                self._session.update(t, seen, view.pose)
                if self._free:
                    aim = self._session.aim
            self._shooter.aimed(t, aim)
        if not self.isVisible():
            return
        height, width = preview.shape[:2]
        self._preview = QImage(
            preview.data, width, height, 3 * width, QImage.Format.Format_BGR888
        ).copy()
        self.update()

    def on_ended(self, reason: str) -> None:
        print(f"stopped: {reason}", file=sys.stderr)
        QApplication.exit(1)

    # From the triggers

    def on_chosen(self) -> None:
        self._key_wanted = False

    def on_pressed(self, t: float) -> None:
        if not self._ready:
            return
        if self._free:
            self._mark(self._shooter.press(t))
        else:
            self._pull(t)

    def on_released(self, t: float) -> None:
        if self._shooter is not None:
            self._shooter.release()

    def on_fired(self, began: float) -> None:
        if not self._ready:
            return
        if self._free:
            self._mark(self._shooter.fire(began, time.monotonic()))
        else:
            self._pull(began)

    def on_again(self) -> None:
        """Calibrate again. The keyboard asks for its trigger key as well."""
        self._key_wanted = True
        self._calibrate_again()

    def on_connected(self, there: bool) -> None:
        self._keyboard_gone = not there
        words = "is back" if there else "is gone. Plug it in again"
        print(f"The trigger keyboard {words}.", flush=True)

    # What the player is doing

    @property
    def _free(self) -> bool:
        return self._session.phase is Step.FREE

    @property
    def _hearing(self) -> bool:
        """Still learning how BAM sounds."""
        return self._listener is not None and not self._listener.ready

    @property
    def _ready(self) -> bool:
        """Whether a trigger shoots, rather than being learned itself."""
        return (
            self._session is not None
            and self._view.phase is Phase.FOLLOW
            and not self._key_wanted
            and not self._hearing
        )

    def _mark(self, point: Point | None) -> None:
        if point is not None:
            self._shots.append((time.monotonic(), point))

    def _pull(self, began: float) -> None:
        session = self._session
        session.pull(began)
        if session.rig is not self._rig:
            self._rig = session.rig
            self._watch.use(session.rig)
            for note in session.notes:
                print(note, flush=True)
        if self._free:
            for line in self._results():
                print(line, flush=True)
            if self._play:
                print("Playing. Ctrl+C here stops it.", flush=True)
                self.hide()

    def _calibrate_again(self) -> None:
        self._shooter.release()
        self._session.restart()
        self._rig = None
        self._watch.use(None)
        if self._play and not self.isVisible():
            self.showFullScreen()

    def _results(self) -> list[str]:
        if not self._session.report:
            return []
        return ["Aim with the dot hidden:"] + [
            f"{a.name}: usually {a.typical:.0f} mm off, worst {a.worst:.0f} mm,"
            f" jitter {a.jitter:.1f} mm"
            for a in self._session.report
        ]

    def balls_report(self) -> list[str]:
        """What to note down, for the terminal."""
        if not self._view.balls:
            return ["The balls were not learned, so there are no results."]
        colours = {colour.name: colour for colour in self._watch.colours}
        lines = [f"The last pictures, at {self._status}:"]
        for ball in self._view.balls:
            colour = colours[ball.name]
            kind = "lit" if colour.lit else "unlit"
            lines.append(f"  {_describe(ball)}, hue {colour.hue:.0f}, {kind}")
        return lines

    # Qt

    def closeEvent(self, event) -> None:
        QApplication.quit()

    def keyPressEvent(self, event) -> None:
        key = event.key()
        if key in (Qt.Key.Key_Escape, Qt.Key.Key_Q):
            self.close()
        elif key == Qt.Key.Key_R:
            self._watch.restart()
        elif key == Qt.Key.Key_C and self._session is not None:
            self._calibrate_again()
        elif key == Qt.Key.Key_B and self._listener is not None:
            self._listener.restart()

    def _lines(self) -> list[str]:
        view = self._view
        if self._keyboard_gone:
            return ["The trigger keyboard is gone. Plug it in again."]
        if view.phase is Phase.READY:
            return [
                "Stand where you will play, with the gun out of the camera's sight.",
                f"Picture of the room in {math.ceil(view.wait)} s",
            ]
        if view.phase is Phase.ROOM:
            return ["Keep the gun out of sight."]
        if view.phase is Phase.LEARN:
            return ["Now point the gun at the screen, all balls in view.", view.problem]
        if self._session is None:
            lines = [_describe(ball) for ball in view.balls]
            return [*lines, view.problem, "R learns the colours again, Esc quits."]
        if self._key_wanted:
            return ["Press the key that will be the trigger."]
        if self._hearing:
            ears = self._listener
            count = f"{ears.learned} of {ears.SHOUTS}"
            return [
                ears.problem,
                f"Shout BAM, with a pause after each one: {count}",
            ]
        return [self._session.problem, *self._session_lines(), view.problem]

    def _session_lines(self) -> list[str]:
        session = self._session
        left = session.shots_left
        match session.phase:
            case Step.FIRST:
                return [f"Aim at the target and shoot when ready. {left} to go."]
            case Step.SECOND:
                return [f"The same targets from here. {left} to go."]
            case Step.MOVE:
                return [
                    "Take a step to the side and back, then shoot.",
                    f"{session.moved_mm / 10:.0f} of"
                    f" {session.asks_to_move / 10:.0f} cm so far",
                ]
            case Step.CHECK | Step.CHECK_ASIDE:
                return [
                    *session.notes,
                    f"Checking, with the aim hidden: shoot each target. {left} to go.",
                ]
            case Step.ASIDE:
                return [
                    "Step to the side for the second half, then shoot.",
                    f"{session.moved_mm / 10:.0f} of"
                    f" {session.asks_to_move / 10:.0f} cm so far",
                ]
        return [*self._results(), "Shoot around. C calibrates again, Esc quits."]

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        width, height = self.width(), self.height()
        painter.fillRect(self.rect(), QColor(18, 20, 24))
        painter.setPen(QColor(225, 228, 232))
        painter.setFont(QFont("sans-serif", max(8, round(height * 0.024))))
        # Small and out of the targets' way once there are targets.
        large = not self._ready
        if self._preview is not None:
            h = height * (0.55 if large else 0.2)
            w = h * self._preview.width() / self._preview.height()
            top = height * (0.04 if large else 0.23)
            area = QRectF((width - w) / 2, top, w, h)
            painter.drawImage(area, self._preview)
            if large:
                self._name_balls(painter, area)
        text = "\n".join([*filter(None, self._lines()), self._status])
        painter.drawText(
            QRectF(0, height * (0.63 if large else 0.55), width, height * 0.35),
            Qt.AlignmentFlag.AlignHCenter,
            text,
        )
        if self._ready:
            self._paint_aim(painter)

    def _paint_aim(self, painter: QPainter) -> None:
        width, height = self.width(), self.height()
        unit = height / 100

        def ring(point: Point, radius: float, colour: QColor, line: float) -> None:
            painter.setPen(QPen(colour, unit * line))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            centre = QPointF(point[0] * width, point[1] * height)
            painter.drawEllipse(centre, unit * radius, unit * radius)

        def dot(point: Point, radius: float, colour: QColor) -> None:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(colour)
            centre = QPointF(point[0] * width, point[1] * height)
            painter.drawEllipse(centre, unit * radius, unit * radius)

        if (target := self._session.target) is not None:
            ring(target, 3, QColor(255, 176, 32), 0.4)
            dot(target, 0.5, QColor(255, 176, 32))
        now = time.monotonic()
        self._shots = [shot for shot in self._shots if now - shot[0] < MARK_S]
        for _, point in self._shots:
            ring(point, 2, QColor(255, 80, 70), 0.5)
        if self._free and (aim := self._session.aim) is not None:
            dot(aim, 1.2, QColor(80, 220, 130))

    def _name_balls(self, painter: QPainter, area: QRectF) -> None:
        """Each name above its ball, one higher than the next, as the balls
        are close together. The preview is a mirror image."""
        scale = area.width() / self._view.width
        line = painter.fontMetrics().height()
        spots = sorted(self._view.spots.items(), key=lambda item: -item[1].x)
        for i, (name, spot) in enumerate(spots):
            x = area.right() - (spot.x + 0.5) * scale
            y = area.top() + (spot.y - spot.r) * scale - 6
            top = y - (len(spots) - i) * line
            painter.drawLine(QPointF(x, y), QPointF(x, top))
            painter.drawText(QPointF(x + 4, top + line * 0.7), name)


def _describe(ball: Ball) -> str:
    said = f"{ball.name}: seen in {100 * ball.found:.0f}% of the pictures"
    if ball.radius is not None:
        said += f", {2 * ball.radius:.0f} px wide"
    if ball.jitter is not None:
        said += f", shakes {ball.jitter:.2f} px"
    return said


def parse(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="boresight-balls",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("gun", type=Path, help="the gun's description, a TOML file")
    parser.add_argument(
        "--show-balls",
        action="store_true",
        help="only show how well the webcam sees the balls",
    )
    parser.add_argument("--play", action="store_true", help="move the real cursor")
    parser.add_argument("--display", help="screen to use, such as HDMI-A-1")
    parser.add_argument(
        "--screen-width",
        type=float,
        metavar="MM",
        help="how wide the picture on it is, when the screen gets that wrong",
    )
    parser.add_argument(
        "--keyboard",
        metavar="USB",
        help=f"the trigger keyboard, as vendor:product (default: a 2%% Milk, {MILK},"
        " if one is connected); none to leave it alone",
    )
    parser.add_argument("--bam", action="store_true", help="shoot by shouting BAM")
    parser.add_argument("--mic", help="microphone, as `pactl list sources` names it")
    parser.add_argument("--camera", help="camera index, or a video file to replay")
    parser.add_argument("--size", default="1920x1080", help="camera picture size")
    parser.add_argument(
        "--exposure",
        type=float,
        default=5.0,
        metavar="MS",
        help="how long each picture is lit, in milliseconds (default: 5, for lit"
        " balls; try 15 for unlit ones)",
    )
    args = parser.parse_args(argv)
    if args.show_balls and args.play:
        parser.error("--show-balls does not play")
    if args.screen_width is not None and args.screen_width <= 0:
        parser.error("--screen-width has to be more than 0")
    return args


def screen_size(screen, width_mm: float | None) -> Point:
    """In mm. The aim is worked out in real lengths, so it has to be known."""
    pixels = screen.size()
    width = width_mm or screen.physicalSize().width()
    if width <= 0:
        raise RuntimeError(
            f"the screen {screen.name()} does not say how big it is: measure the"
            " picture's width and give it as --screen-width, in millimetres"
        )
    return float(width), width * pixels.height() / pixels.width()


def choose_keyboard(asked: str | None, bam: bool) -> str | None:
    """The trigger keyboard to use, checked, or None for BAM alone."""
    if asked == "none":
        usb = None
    elif asked is not None:
        usb = asked.lower()
    else:
        there = any(node.usb == MILK for node in list_nodes())
        usb = MILK if there or not bam else None
    if usb is None and not bam:
        raise TriggerError("no trigger is left: add --bam, or give a --keyboard")
    if usb is not None:
        check(usb, list_nodes())
    return usb


def main(argv: list[str] | None = None) -> int:
    args = parse(argv)
    size = tuple(map(int, args.size.split("x")))
    app = QApplication.instance() or QApplication(sys.argv[:1])
    # Hiding the window to play must not end the program.
    app.setQuitOnLastWindowClosed(False)

    running = []  # what to stop at the end, last started first
    try:
        gun = read_gun(args.gun)
        screens = {screen.name(): screen for screen in app.screens()}
        if args.display is not None and args.display not in screens:
            raise RuntimeError(f"no display {args.display}, only {', '.join(screens)}")
        screen = screens[args.display] if args.display else app.primaryScreen()
        watch = Watch(gun, size)
        if args.show_balls:
            window = Window(watch, gun)
        else:
            window = set_up_play(args, watch, gun, screen, size, running)

        live = args.camera is None or args.camera.isdigit()
        source = str(find_camera()) if args.camera is None else args.camera
        capture = open_camera(source, size)
        if live:
            steady = SteadyPicture(Controls(f"/dev/video{source}"), args.exposure)
            steady.__enter__()
            running.append(steady.close)
        worker = Worker(capture, watch.look, draw_spots, live)
        running.append(worker.stop)
        worker.tracked.connect(window.on_tracked)
        worker.ended.connect(window.on_ended)
        window.setScreen(screen)
        window.setGeometry(screen.geometry())
        window.showFullScreen()
        worker.start()
        # Python runs the handlers at the next camera picture.
        for sign in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sign, lambda *_: app.quit())
        result = app.exec()
        if args.show_balls:
            print("\n".join(window.balls_report()), flush=True)
        return result
    except (
        BackendError,
        CursorBackendUnavailable,
        GunError,
        MicrophoneError,
        TriggerError,
        RuntimeError,
        OSError,
    ) as error:
        print(f"boresight-balls: {error}", file=sys.stderr)
        return 1
    finally:
        for stop in reversed(running):
            stop()


def set_up_play(args, watch, gun, screen, size, running) -> Window:
    """The triggers, the cursor and the session, wired to a window."""
    screen_mm = screen_size(screen, args.screen_width)
    print(
        f"The screen is {screen_mm[0]:.0f} mm wide. If that is wrong, give the"
        " right width with --screen-width.",
        flush=True,
    )
    usb = choose_keyboard(args.keyboard, args.bam)
    cursor = default_cursor_backend() if args.play else NoCursor()
    shooter = Shooter(cursor)
    running.append(shooter.close)
    if args.play:
        show_on(cursor, screen.name())
    listener = None
    if args.bam:
        voice = LocalModels(
            {name: model_path(name) for name in ("mel", "speech")}, threads=1
        )
        listener = BamListener(SpeechEmbedding(voice))
    window = Window(
        watch,
        gun,
        Session(gun, screen_mm, size, check=not args.play),
        shooter,
        keyboard=usb is not None,
        listener=listener,
        play=args.play,
    )
    if listener is not None:
        ears = Ears(listener, args.mic)
        ears.fired.connect(window.on_fired)
        ears.ended.connect(window.on_ended)
        running.append(ears.stop)
        ears.start()
    if usb is not None:
        hand = Hand(window)
        hand.chosen.connect(window.on_chosen)
        hand.pressed.connect(window.on_pressed)
        hand.released.connect(window.on_released)
        hand.again.connect(window.on_again)
        hand.connected.connect(window.on_connected)
        keys = Keys(
            usb,
            chosen=hand.chosen.emit,
            pressed=hand.pressed.emit,
            released=hand.released.emit,
            again=hand.again.emit,
            connected=hand.connected.emit,
        )
        running.append(keys.stop)
        keys.start()
    return window


if __name__ == "__main__":
    raise SystemExit(main())
