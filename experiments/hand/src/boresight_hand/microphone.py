"""The microphone, as 10 ms blocks with the time each one was heard.

Reads from `parec` or `pw-record`, one of which any desktop with PulseAudio
or PipeWire has. A Python audio library would need PortAudio installed on
the system.
"""

from __future__ import annotations

import shutil
import subprocess
import threading
import time
from collections.abc import Callable

import numpy as np

from boresight_hand.voice import HOP, RATE


class MicrophoneError(RuntimeError):
    pass


def recorder_command(device: str | None, which=shutil.which) -> list[str]:
    """The command that writes 16-bit mono at RATE to stdout."""
    if which("parec"):
        command = [
            "parec", "--raw", "--format=s16le", f"--rate={RATE}", "--channels=1",
            "--latency-msec=10",
        ]  # fmt: skip
        return [*command, f"--device={device}"] if device else command
    if which("pw-record"):
        command = [
            "pw-record", "--raw", "--format=s16", f"--rate={RATE}", "--channels=1",
            "--latency=10ms",
        ]  # fmt: skip
        return [*command, *([f"--target={device}"] if device else []), "-"]
    raise MicrophoneError("needs parec or pw-record to hear the microphone")


class Microphone:
    """Calls `heard(samples, t)` for each block, on a thread of its own, and
    `ended(reason)` if the recorder stops by itself."""

    def __init__(
        self,
        heard: Callable[[np.ndarray, float], None],
        ended: Callable[[str], None],
        command: list[str],
    ) -> None:
        self._heard = heard
        self._ended = ended
        self._stopping = threading.Event()
        try:
            self._process = subprocess.Popen(
                command, stdout=subprocess.PIPE, stderr=subprocess.PIPE
            )
        except OSError as error:
            raise MicrophoneError(f"could not start {command[0]}: {error}") from error
        self._thread = threading.Thread(target=self._run, name="mic", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def _run(self) -> None:
        reason = "the microphone stopped"
        try:
            while block := self._process.stdout.read(2 * HOP):
                t = time.monotonic()
                samples = np.frombuffer(block[: len(block) // 2 * 2], "<i2") / 32768
                self._heard(samples, t)
            if said := self._process.stderr.read().decode(errors="replace").strip():
                reason = said.splitlines()[-1]
        except Exception as error:
            reason = str(error)
        if not self._stopping.is_set():
            self._ended(reason)

    def stop(self) -> None:
        self._stopping.set()
        self._process.terminate()
        self._process.wait(timeout=5)
        if self._thread.is_alive():
            self._thread.join(timeout=2)
