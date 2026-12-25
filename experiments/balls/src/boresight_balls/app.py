"""Aim at the screen with a gun that carries coloured balls.

So far this finds the balls and shows how well the webcam sees them. Aiming
and shooting come next.
"""

from __future__ import annotations

import argparse
import math
import signal
import sys
from collections import deque
from dataclasses import dataclass, field, replace
from enum import Enum
from pathlib import Path

import cv2
import numpy as np
from boresight_hand.desktop import Worker, find_camera, open_camera
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter
from PySide6.QtWidgets import QApplication, QWidget

from boresight_balls.camera import Controls, SteadyPicture
from boresight_balls.finder import Finder, Learner, Spot
from boresight_balls.gun import Gun, GunError, read_gun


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
    width: int = 1920  # of the picture, px


class Watch:
    """Goes from the empty room to following the balls, a picture at a time.

    `look` runs on the camera's thread. `restart` may come from another.
    """

    READY_S = 5.0
    ROOM_S = 1.0
    RECENT = 150  # pictures the numbers are made from

    def __init__(self, gun: Gun) -> None:
        self._gun = gun
        self._again = True
        self.colours = []

    def restart(self) -> None:
        self._again = True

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
                self._finder = Finder(self._gun, colours, self._learner.room())
            return View(Phase.LEARN, self._learner.spots, self._learner.problem)
        spots = self._finder.follow(frame)
        self._recent.append(spots)
        missing = [name for name in self._gun.names if name not in spots]
        problem = f"Not seen: {', '.join(missing)}." if missing else ""
        return View(Phase.FOLLOW, spots, problem, balls=self._balls())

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


class Window(QWidget):
    def __init__(self, watch: Watch) -> None:
        super().__init__()
        self.setWindowTitle("Boresight ball tracking")
        self._watch = watch
        self._view = View(Phase.READY, {}, wait=Watch.READY_S)
        self._preview: QImage | None = None
        self._status = "Starting the camera"

    def on_tracked(self, t, view: View, preview, ms, fps) -> None:
        if view.phase is Phase.FOLLOW and self._view.phase is not Phase.FOLLOW:
            print("Learned the balls. Close the window for the results.", flush=True)
        self._view = view
        height, width = preview.shape[:2]
        self._preview = QImage(
            preview.data, width, height, 3 * width, QImage.Format.Format_BGR888
        ).copy()
        self._status = f"{fps:.0f} fps · {ms:.0f} ms a picture"
        self.update()

    def on_ended(self, reason: str) -> None:
        print(f"stopped: {reason}", file=sys.stderr)
        QApplication.exit(1)

    def closeEvent(self, event) -> None:
        QApplication.quit()

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key.Key_Escape, Qt.Key.Key_Q):
            self.close()
        elif event.key() == Qt.Key.Key_R:
            self._watch.restart()

    def report(self) -> list[str]:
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

    def _lines(self) -> list[str]:
        view = self._view
        if view.phase is Phase.READY:
            return [
                "Stand where you will play, with the gun out of the camera's sight.",
                f"Picture of the room in {math.ceil(view.wait)} s",
            ]
        if view.phase is Phase.ROOM:
            return ["Keep the gun out of sight."]
        if view.phase is Phase.LEARN:
            return ["Now point the gun at the screen, all balls in view.", view.problem]
        lines = [_describe(ball) for ball in view.balls]
        return [*lines, view.problem, "R learns the colours again, Esc quits."]

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        width, height = self.width(), self.height()
        painter.fillRect(self.rect(), QColor(18, 20, 24))
        painter.setPen(QColor(225, 228, 232))
        painter.setFont(QFont("sans-serif", max(8, round(height * 0.024))))
        if self._preview is not None:
            h = height * 0.55
            w = h * self._preview.width() / self._preview.height()
            area = QRectF((width - w) / 2, height * 0.04, w, h)
            painter.drawImage(area, self._preview)
            self._name_balls(painter, area)
        text = "\n".join([*filter(None, self._lines()), self._status])
        painter.drawText(
            QRectF(0, height * 0.63, width, height * 0.35),
            Qt.AlignmentFlag.AlignHCenter,
            text,
        )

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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="boresight-balls",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("gun", type=Path, help="the gun's description, a TOML file")
    parser.add_argument(
        "--show-balls",
        action="store_true",
        help="learn the balls' colours and show how well they are seen",
    )
    parser.add_argument("--display", help="screen to use, such as HDMI-A-1")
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
    if not args.show_balls:
        parser.error("only --show-balls works so far")
    width, height = map(int, args.size.split("x"))

    app = QApplication.instance() or QApplication(sys.argv[:1])
    screens = {screen.name(): screen for screen in app.screens()}
    if args.display is not None and args.display not in screens:
        parser.error(f"no display {args.display}, only {', '.join(screens)}")
    screen = screens[args.display] if args.display else app.primaryScreen()

    running = []  # what to stop at the end, last started first
    try:
        watch = Watch(read_gun(args.gun))
        window = Window(watch)
        live = args.camera is None or args.camera.isdigit()
        source = str(find_camera()) if args.camera is None else args.camera
        capture = open_camera(source, (width, height))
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
        print("\n".join(window.report()), flush=True)
        return result
    except (GunError, RuntimeError, OSError) as error:
        print(f"boresight-balls: {error}", file=sys.stderr)
        return 1
    finally:
        for stop in reversed(running):
            stop()


if __name__ == "__main__":
    raise SystemExit(main())
