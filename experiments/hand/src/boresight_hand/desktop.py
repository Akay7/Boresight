"""What an experiment with a webcam and a TV needs from the desktop: the
camera, the microphone, and the cursor on the right screen. The coloured-ball
experiment (`experiments/balls`) uses it too."""

from __future__ import annotations

import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtCore import QObject, Signal

from boresight_hand.microphone import Microphone, recorder_command
from boresight_hand.voice import BamListener

PREVIEW_WIDTH = 480


class NoCursor:
    """The test window draws the aim itself."""

    def move_absolute(self, x: float, y: float) -> None: ...
    def click(self) -> None: ...
    def press(self) -> None: ...
    def release(self) -> None: ...
    def idle(self) -> None: ...


class Ears(QObject):
    """The microphone and the listener, on the microphone's thread."""

    fired = Signal(float)  # when the shout began
    ended = Signal(str)

    def __init__(self, listener: BamListener, device: str | None) -> None:
        super().__init__()
        self.listener = listener
        self._microphone = Microphone(
            self._heard, self.ended.emit, recorder_command(device)
        )

    def start(self) -> None:
        self._microphone.start()

    def stop(self) -> None:
        self._microphone.stop()

    def _heard(self, samples: np.ndarray, t: float) -> None:
        for began in self.listener.feed(samples, t):
            self.fired.emit(began)


def find_camera() -> int:
    """The first real colour camera. Index 0 may be a virtual camera, and
    laptops list an infrared one for face login."""
    for entry in sorted(
        Path("/sys/class/video4linux").glob("video*"), key=lambda p: int(p.name[5:])
    ):
        name = (entry / "name").read_text().lower()
        first = (entry / "index").read_text().strip() == "0"
        if first and "virtual" not in name and "ir camera" not in name:
            return int(entry.name[5:])
    return 0


def open_camera(source: str | None, size: tuple[int, int]) -> cv2.VideoCapture:
    if source is not None and not source.isdigit():
        capture = cv2.VideoCapture(source)
    else:
        capture = cv2.VideoCapture(find_camera() if source is None else int(source))
        # Most webcams reach 30 fps at this size only as Motion-JPEG.
        capture.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter.fourcc(*"MJPG"))
        capture.set(cv2.CAP_PROP_FRAME_WIDTH, size[0])
        capture.set(cv2.CAP_PROP_FRAME_HEIGHT, size[1])
        # With only one buffer the driver drops every third picture.
        capture.set(cv2.CAP_PROP_BUFFERSIZE, 2)
    if not capture.isOpened():
        raise RuntimeError("could not open the camera")
    return capture


class Worker(QObject):
    """Camera and tracker, on a thread of their own.

    `process` gets each picture and its time, and `draw` marks the result on
    the small preview, given its scale.
    """

    # time, result, preview picture, tracking ms, frames a second
    tracked = Signal(float, object, object, float, float)
    ended = Signal(str)

    def __init__(
        self,
        capture: cv2.VideoCapture,
        process: Callable[[np.ndarray, float], object],
        draw: Callable[[np.ndarray, float, object], None],
        live: bool = True,
    ) -> None:
        super().__init__()
        self._live = live
        self._capture = capture
        self._process = process
        self._draw = draw
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="tracker", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=2)

    def _run(self) -> None:
        reason = "the camera stopped"
        try:
            fps, last = 0.0, time.monotonic()
            # A camera waits for each frame; a file has to be held back.
            pause = (
                0.0 if self._live else 1 / (self._capture.get(cv2.CAP_PROP_FPS) or 30)
            )
            while not self._stop.is_set():
                ok, frame = self._capture.read()
                if not ok:
                    break
                t = time.monotonic()
                result = self._process(frame, t)
                ms = (time.monotonic() - t) * 1000
                fps += 0.1 * (1 / max(t - last, 1e-3) - fps)
                last = t
                preview = self._preview(frame, result)
                self.tracked.emit(t, result, preview, ms, fps)
                if pause:
                    self._stop.wait(max(0.0, t + pause - time.monotonic()))
        except Exception as error:
            reason = str(error)
        finally:
            self._capture.release()
            if not self._stop.is_set():
                self.ended.emit(reason)

    def _preview(self, frame: np.ndarray, result: object) -> np.ndarray:
        scale = PREVIEW_WIDTH / frame.shape[1]
        small = cv2.resize(frame, None, fx=scale, fy=scale)
        self._draw(small, scale, result)
        return np.ascontiguousarray(small[:, ::-1])  # as in a mirror


def show_on(cursor, name: str) -> None:
    """Keep the cursor on the screen that was calibrated."""
    from boresight.displays import Display, DisplayError
    from boresight.inject import Rect

    try:
        cursor.show_on(Display(name, Rect(0, 0, 1, 1)))
    except DisplayError as error:
        print(f"could not keep the cursor on {name}: {error}", file=sys.stderr)
