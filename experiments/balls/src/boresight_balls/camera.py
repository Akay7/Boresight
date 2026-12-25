"""Holds the webcam's picture still: exposure, gain and colours.

A webcam left alone brightens and tints its picture as the TV changes, and
with it the balls' colours. OpenCV cannot turn off the automatic frame rate,
so this talks to the kernel (V4L2) directly.
"""

from __future__ import annotations

import fcntl
import os
import struct
from collections.abc import Callable

# linux/videodev2.h: VIDIOC_G_CTRL, VIDIOC_S_CTRL and VIDIOC_QUERYCTRL.
_GET = 0xC008561B
_SET = 0xC008561C
_QUERY = 0xC0445624
_CONTROL = struct.Struct("Ii")
_QUERIED = struct.Struct("II32siiiiI8x")

# linux/v4l2-controls.h
AUTO_WHITE_BALANCE = 0x0098090C
GAIN = 0x00980913
WHITE_BALANCE = 0x0098091A
AUTO_EXPOSURE = 0x009A0901
EXPOSURE = 0x009A0902
AUTO_FRAME_RATE = 0x009A0903

MANUAL = 1  # V4L2_EXPOSURE_MANUAL


class Controls:
    """The settings of one webcam."""

    def __init__(self, path: str) -> None:
        self._fd = os.open(path, os.O_RDWR | os.O_NONBLOCK)

    def get(self, control: int) -> int:
        answer = fcntl.ioctl(self._fd, _GET, _CONTROL.pack(control, 0))
        return _CONTROL.unpack(answer)[1]

    def set(self, control: int, value: int) -> None:
        fcntl.ioctl(self._fd, _SET, _CONTROL.pack(control, value))

    def limits(self, control: int) -> tuple[int, int]:
        asked = _QUERIED.pack(control, 0, b"", 0, 0, 0, 0, 0)
        answer = _QUERIED.unpack(fcntl.ioctl(self._fd, _QUERY, asked))
        return answer[3], answer[4]

    def close(self) -> None:
        os.close(self._fd)


class SteadyPicture:
    """Fixes the settings while it is open, then puts the old ones back.

    `exposure_ms` is how long each picture is lit. White balance and gain
    stay at what they are when it starts.
    """

    def __init__(
        self,
        controls: Controls,
        exposure_ms: float,
        report: Callable[[str], None] = print,
    ) -> None:
        self._controls = controls
        self._exposure = round(exposure_ms * 10)  # the kernel counts 0.1 ms
        self._report = report
        self._before: list[tuple[int, int, str]] = []

    def __enter__(self) -> SteadyPicture:
        try:
            # Each automatic goes off before the value it would overwrite.
            self._fix(AUTO_EXPOSURE, "automatic exposure", MANUAL)
            self._fix(EXPOSURE, "the exposure", self._exposure)
            self._fix(AUTO_FRAME_RATE, "the frame rate", 0)
            self._fix(AUTO_WHITE_BALANCE, "automatic white balance", 0)
            self._fix(WHITE_BALANCE, "the white balance")
            self._fix(GAIN, "the gain")
        except BaseException:
            self.close()
            raise
        return self

    def _fix(self, control: int, name: str, value: int | None = None) -> None:
        try:
            before = self._controls.get(control)
            if value is None:
                value = before
            else:
                low, high = self._controls.limits(control)
                value = min(high, max(low, value))
            self._before.append((control, before, name))
            self._controls.set(control, value)
        except OSError:
            self._report(f"This webcam cannot fix {name}.")

    def __exit__(self, *_: object) -> None:
        self.close()

    def close(self) -> None:
        # Backwards, so that the automatics come back on last.
        while self._before:
            control, value, name = self._before.pop()
            try:
                self._controls.set(control, value)
            except OSError as error:
                self._report(f"could not put {name} back to {value}: {error}")
        self._controls.close()
