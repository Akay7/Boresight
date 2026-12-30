"""The trigger: a small USB keyboard on the gun, such as a 2% Milk.

Only the chosen keyboard is opened, and it is taken for this program alone,
so its keys do not type into the game.
"""

from __future__ import annotations

import os
import select
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

# The 2% Milk, as QMK names it.
MILK = "5342:3225"


class TriggerError(RuntimeError):
    """The keyboard cannot be used. The message says what to do."""


@dataclass(frozen=True)
class Node:
    """One input device of a keyboard. A keyboard may have several."""

    path: str
    usb: str  # vendor:product, in hexadecimal
    name: str


def list_nodes(root: Path = Path("/sys/class/input")) -> list[Node]:
    """The USB input devices, also those this user may not read."""
    nodes = []
    for entry in sorted(root.glob("event*"), key=lambda p: int(p.name[5:])):
        try:
            of = entry / "device"
            if (of / "id/bustype").read_text().strip() != "0003":  # BUS_USB
                continue
            vendor, product = (
                (of / "id" / part).read_text().strip() for part in ("vendor", "product")
            )
            keys = (of / "capabilities/key").read_text().split()
            if not any(int(word, 16) for word in keys):
                continue
            name = (of / "name").read_text().strip()
        except OSError, ValueError:  # unplugged meanwhile
            continue
        nodes.append(Node(f"/dev/input/{entry.name}", f"{vendor}:{product}", name))
    return nodes


def rule(usb: str) -> str:
    """The udev rule that lets the user at the screen read this keyboard."""
    vendor, product = usb.split(":")
    return (
        'SUBSYSTEM=="input", KERNEL=="event*",'
        f' ATTRS{{idVendor}}=="{vendor}", ATTRS{{idProduct}}=="{product}",'
        ' TAG+="uaccess"'
    )


RULE_FILE = "/etc/udev/rules.d/70-boresight-trigger.rules"


def check(usb: str, nodes: list[Node], may_read=lambda p: os.access(p, os.R_OK)):
    """Raises TriggerError unless the keyboard is there and may be read."""
    mine = [node for node in nodes if node.usb == usb]
    if not mine:
        others = sorted({f"{node.usb} {node.name}" for node in nodes})
        found = "\n".join(f"  {other}" for other in others) or "  none"
        raise TriggerError(
            f"no keyboard {usb} is connected. Connect it, choose another with"
            " --keyboard, or shoot by shouting with --bam. USB devices with"
            f" keys:\n{found}"
        )
    if not all(may_read(node.path) for node in mine):
        raise TriggerError(
            f"this user may not read the keyboard {usb}. Allow it, and no other,"
            f" with this line in {RULE_FILE}:\n\n"
            f"  {rule(usb)}\n\n"
            "Then run `sudo udevadm control --reload` and plug the keyboard in"
            " again."
        )


def open_node(path: str):
    from evdev import InputDevice

    return InputDevice(path)


class Keys:
    """Reads the keyboard on a thread of its own.

    The first key pressed becomes the trigger. Holding any other for two
    seconds asks for a new calibration, and then the trigger is learned anew.
    The callbacks run on that thread.
    """

    HOLD_S = 2.0
    LOOK_S = 0.5  # how often to look for an unplugged keyboard

    def __init__(
        self,
        usb: str,
        *,
        chosen: Callable[[], None],
        pressed: Callable[[float], None],
        released: Callable[[float], None],
        again: Callable[[], None],
        connected: Callable[[bool], None],
        nodes: Callable[[], list[Node]] = list_nodes,
        open_node=open_node,
        wait=select.select,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._usb = usb
        self._chosen, self._pressed, self._released = chosen, pressed, released
        self._again, self._connected = again, connected
        self._nodes, self._open_node, self._wait = nodes, open_node, wait
        self._clock = clock
        self._devices: list = []
        self._down = False
        self._other: tuple[int, float] | None = None  # key, and since when
        self.trigger: int | None = None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="trigger", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        """The keyboard types as usual again after this."""
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join(timeout=2)
        self._close()

    def _run(self) -> None:
        there = True  # the program checked before it started this
        while not self._stop.is_set():
            if not self._devices and not self._open():
                if there:
                    there = False
                    self._connected(False)
                self._stop.wait(self.LOOK_S)
                continue
            if not there:
                there = True
                self._connected(True)
            self.step()

    def _open(self) -> bool:
        try:
            for node in self._nodes():
                if node.usb == self._usb:
                    device = self._open_node(node.path)
                    self._devices.append(device)
                    device.grab()
        except OSError:  # gone again, or not yet readable after plugging in
            self._close()
        return bool(self._devices)

    def _close(self) -> None:
        for device in self._devices:
            try:
                device.close()  # this also gives the keyboard back
            except OSError:
                pass
        self._devices = []

    def step(self) -> None:
        """Handles what the keyboard says within a tenth of a second."""
        try:
            for device in self._wait(self._devices, [], [], 0.1)[0]:
                for event in device.read():
                    if event.type == 1 and event.value in (0, 1):  # EV_KEY, no repeats
                        self._key(event.code, event.value == 1)
        except OSError:
            self._close()
            self._other = None
            self._let_go()
        if self._other is not None and self._clock() - self._other[1] >= self.HOLD_S:
            self._other = None
            self._let_go()
            self.trigger = None
            self._again()

    def _key(self, code: int, down: bool) -> None:
        if self.trigger is None:
            if down:
                self.trigger = code
                self._chosen()
        elif code == self.trigger:
            if down and not self._down:
                self._down = True
                self._pressed(self._clock())
            elif not down:
                self._let_go()
        elif down:
            self._other = (code, self._clock())
        elif self._other is not None and self._other[0] == code:
            self._other = None

    def _let_go(self) -> None:
        if self._down:
            self._down = False
            self._released(self._clock())
