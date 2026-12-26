"""Aim at the screen with a bare hand, and shoot by shouting BAM.

Without --play this is a test window: calibrate by pointing, measure the
aim, then try it on the window itself. With --play the window goes away
after the calibration, and the hand moves the real cursor.
"""

from __future__ import annotations

import argparse
import signal
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from boresight.inject import CursorBackendUnavailable, default_cursor_backend
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen
from PySide6.QtWidgets import QApplication, QWidget

from boresight_hand.aim import AIM_POINTS, Phase, Session
from boresight_hand.backend import BackendError, LocalModels
from boresight_hand.desktop import Ears, NoCursor, Worker, open_camera, show_on
from boresight_hand.microphone import MicrophoneError
from boresight_hand.models import model_path
from boresight_hand.npu import npu_models
from boresight_hand.shooter import Shooter
from boresight_hand.tracker import HandTracker
from boresight_hand.voice import BamListener, SpeechEmbedding

MARK_S = 1.5  # how long a shot stays on the test window


def draw_landmarks(
    small: np.ndarray, scale: float, landmarks: np.ndarray | None
) -> None:
    if landmarks is not None:
        for x, y in landmarks * scale:
            cv2.circle(small, (round(x), round(y)), 2, (80, 255, 80), -1)


class Window(QWidget):
    def __init__(
        self,
        session: Session,
        shooter: Shooter,
        unit: str,
        backend: str,
        listener: BamListener | None = None,
        play: bool = False,
    ) -> None:
        super().__init__()
        self.setWindowTitle("Boresight hand tracking")
        self.setCursor(Qt.CursorShape.BlankCursor)
        self._session = session
        self._unit = unit
        self._shooter = shooter
        self._backend = backend
        self._listener = listener
        self._play = play
        self._shots: list[tuple[float, tuple[float, float]]] = []
        self._preview: QImage | None = None
        self._status = "Starting the camera"

    def on_tracked(self, t, landmarks, preview, ms, fps) -> None:
        before = self._session.phase
        if not self._learning:
            self._session.update(t, landmarks)
        self._shooter.aimed(t, self._session.aim)
        if self._play and before is not self._session.phase is Phase.FREE:
            print("Playing. Ctrl+C here stops it.", flush=True)
            self.hide()
        if before is Phase.CHECK and self._session.phase is Phase.FREE:
            print("\n".join(self._report()), flush=True)
        height, width = preview.shape[:2]
        self._preview = QImage(
            preview.data, width, height, 3 * width, QImage.Format.Format_BGR888
        ).copy()
        seen = "hand" if landmarks is not None else "no hand"
        self._status = f"{seen} · {fps:.0f} fps · {ms:.0f} ms · {self._backend}"
        self.update()

    def on_fired(self, began: float) -> None:
        now = time.monotonic()
        if (point := self._shooter.fire(began, now)) is not None:
            self._shots.append((now, point))
            self.update()

    def on_ended(self, reason: str) -> None:
        print(f"stopped: {reason}", file=sys.stderr)
        QApplication.exit(1)

    def closeEvent(self, event) -> None:
        QApplication.quit()

    @property
    def _learning(self) -> bool:
        return self._listener is not None and not self._listener.ready

    def _report(self) -> list[str]:
        u = self._unit
        return ["Aim with the dot hidden:"] + [
            f"{a.name}: usually {a.typical:.0f} {u} off, worst {a.worst:.0f} {u},"
            f" jitter {a.jitter:.1f} {u}"
            for a in self._session.report
        ]

    def keyPressEvent(self, event) -> None:
        key = event.key()
        if key in (Qt.Key.Key_Escape, Qt.Key.Key_Q):
            self.close()
        elif key == Qt.Key.Key_C:
            self._session.restart()
        elif key == Qt.Key.Key_B and self._listener is not None:
            self._listener.restart()
        elif Qt.Key.Key_1 <= key < Qt.Key.Key_1 + len(AIM_POINTS):
            self._session.use(key - Qt.Key.Key_1)

    def _lines(self) -> list[str]:
        session = self._session
        if self._learning:
            ears = self._listener
            count = f"{ears.learned} of {ears.SHOUTS}"
            lines = [f"Shout BAM, with a pause after each one: {count}"]
            return [ears.problem, *lines] if ears.problem else lines
        if session.phase is Phase.CALIBRATE:
            lines = ["Point at the target with your index finger and hold still."]
            return [session.problem, *lines] if session.problem else lines
        if session.phase is Phase.CHECK:
            return ["Checking: keep pointing at each target. The aim is hidden."]
        name = list(AIM_POINTS)[session.aim_with]
        return [*self._report(), f"Aiming with the {name}. 1-3 change it, C again."]

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        width, height = self.width(), self.height()
        painter.fillRect(self.rect(), QColor(18, 20, 24))
        unit = height / 100

        painter.setFont(QFont("sans-serif", max(8, round(unit * 1.6))))
        painter.setPen(QColor(225, 228, 232))
        text = "\n".join([*self._lines(), self._status])
        area = QRectF(0, height * 0.56, width, height * 0.25)
        painter.drawText(area, Qt.AlignmentFlag.AlignHCenter, text)
        if self._preview is not None:
            w = width * 0.16
            h = w * self._preview.height() / self._preview.width()
            painter.drawImage(
                QRectF((width - w) / 2, height * 0.44 - h, w, h), self._preview
            )

        if not self._learning and (target := self._session.target) is not None:
            centre = QPointF(target[0] * width, target[1] * height)
            painter.setPen(QPen(QColor(255, 176, 32), unit * 0.4))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(centre, unit * 3, unit * 3)
            painter.setBrush(QColor(255, 176, 32))
            painter.drawEllipse(centre, unit * 0.5, unit * 0.5)
        now = time.monotonic()
        self._shots = [shot for shot in self._shots if now - shot[0] < MARK_S]
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(255, 80, 70), unit * 0.5))
        for _, (x, y) in self._shots:
            painter.drawEllipse(QPointF(x * width, y * height), unit * 2, unit * 2)
        if (aim := self._session.aim) is not None:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(80, 220, 130))
            painter.drawEllipse(
                QPointF(aim[0] * width, aim[1] * height), unit * 1.2, unit * 1.2
            )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="boresight-hand",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--display", help="screen to use, such as HDMI-A-1")
    parser.add_argument("--bam", action="store_true", help="shoot by shouting BAM")
    parser.add_argument("--play", action="store_true", help="move the real cursor")
    parser.add_argument("--camera", help="camera index, or a video file to replay")
    parser.add_argument("--size", default="1920x1080", help="camera picture size")
    parser.add_argument("--mic", help="microphone, as `pactl list sources` names it")
    parser.add_argument(
        "--npu",
        metavar="DIR",
        type=Path,
        help="run the hand models on an AMD NPU; DIR is where npu/install.sh put"
        " AMD's runtime",
    )
    args = parser.parse_args(argv)
    width, height = map(int, args.size.split("x"))

    app = QApplication(sys.argv[:1])
    # Hiding the window to play must not end the program.
    app.setQuitOnLastWindowClosed(False)
    screens = {screen.name(): screen for screen in app.screens()}
    if args.display is not None and args.display not in screens:
        parser.error(f"no display {args.display}, only {', '.join(screens)}")
    screen = screens[args.display] if args.display else app.primaryScreen()

    running = []  # what to stop at the end, last started first
    try:
        paths = {name: model_path(name) for name in ("palm", "hand")}
        if args.npu:
            print("Loading the models on the NPU. The first time takes minutes.")
            models = npu_models(args.npu, paths)
        else:
            models = LocalModels(paths)
        running.append(models.close)
        cursor = default_cursor_backend() if args.play else NoCursor()
        shooter = Shooter(cursor)
        running.append(shooter.close)
        if args.play:
            show_on(cursor, screen.name())
        ears = None
        if args.bam:
            voice = LocalModels(
                {name: model_path(name) for name in ("mel", "speech")}, threads=1
            )
            ears = Ears(BamListener(SpeechEmbedding(voice)), args.mic)
            running.append(ears.stop)

        # A screen that does not know its size is measured in pixels.
        mm, px = screen.physicalSize(), screen.size()
        known = mm.width() > 0 and mm.height() > 0
        extent = mm if known else px
        window = Window(
            Session((extent.width(), extent.height()), check=not args.play),
            shooter,
            "mm" if known else "px",
            models.name,
            ears.listener if ears else None,
            args.play,
        )
        live = args.camera is None or args.camera.isdigit()
        tracker = HandTracker(models)
        worker = Worker(
            open_camera(args.camera, (width, height)),
            lambda frame, t: tracker.process(frame),
            draw_landmarks,
            live,
        )
        running.append(worker.stop)
        worker.tracked.connect(window.on_tracked)
        worker.ended.connect(window.on_ended)
        if ears:
            ears.fired.connect(window.on_fired)
            ears.ended.connect(window.on_ended)
            ears.start()
        window.setScreen(screen)
        window.setGeometry(screen.geometry())
        window.showFullScreen()
        worker.start()
        # Python runs the handler at the next camera frame.
        signal.signal(signal.SIGINT, lambda *_: app.quit())
        return app.exec()
    except (
        BackendError,
        CursorBackendUnavailable,
        MicrophoneError,
        RuntimeError,
        OSError,
    ) as error:
        print(f"boresight-hand: {error}", file=sys.stderr)
        return 1
    finally:
        for stop in reversed(running):
            stop()


if __name__ == "__main__":
    sys.exit(main())
