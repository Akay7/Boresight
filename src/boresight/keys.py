"""The keyboard keys a gun's button can be set to, by name.

Every name stands for a position on a US keyboard, not for the character
that position types: games read positions, and the desktop's layout
decides the character. Each key has the code of that position on every
platform, so one settings file works on all three.

- Linux: the kernel's event code (`linux/input-event-codes.h`).
- Windows: the scan code, and whether it is an "extended" one. Not the
  virtual key, which many games never look at.
- macOS: the virtual key code (`kVK_*` in Carbon's `Events.h`), which
  despite its name is a position too.
"""

from __future__ import annotations

from typing import NamedTuple


class Key(NamedTuple):
    linux: int
    windows: int
    extended: bool
    mac: int


def _main(linux: int, mac: int) -> Key:
    # On the main block, Linux took its codes from the PC's scan codes,
    # which are also what Windows uses.
    return Key(linux, linux, False, mac)


def _extended(linux: int, windows: int, mac: int) -> Key:
    return Key(linux, windows, True, mac)


KEYS: dict[str, Key] = {
    "a": _main(30, 0),
    "b": _main(48, 11),
    "c": _main(46, 8),
    "d": _main(32, 2),
    "e": _main(18, 14),
    "f": _main(33, 3),
    "g": _main(34, 5),
    "h": _main(35, 4),
    "i": _main(23, 34),
    "j": _main(36, 38),
    "k": _main(37, 40),
    "l": _main(38, 37),
    "m": _main(50, 46),
    "n": _main(49, 45),
    "o": _main(24, 31),
    "p": _main(25, 35),
    "q": _main(16, 12),
    "r": _main(19, 15),
    "s": _main(31, 1),
    "t": _main(20, 17),
    "u": _main(22, 32),
    "v": _main(47, 9),
    "w": _main(17, 13),
    "x": _main(45, 7),
    "y": _main(21, 16),
    "z": _main(44, 6),
    "0": _main(11, 29),
    "1": _main(2, 18),
    "2": _main(3, 19),
    "3": _main(4, 20),
    "4": _main(5, 21),
    "5": _main(6, 23),
    "6": _main(7, 22),
    "7": _main(8, 26),
    "8": _main(9, 28),
    "9": _main(10, 25),
    "f1": _main(59, 122),
    "f2": _main(60, 120),
    "f3": _main(61, 99),
    "f4": _main(62, 118),
    "f5": _main(63, 96),
    "f6": _main(64, 97),
    "f7": _main(65, 98),
    "f8": _main(66, 100),
    "f9": _main(67, 101),
    "f10": _main(68, 109),
    "f11": _main(87, 103),
    "f12": _main(88, 111),
    "space": _main(57, 49),
    "enter": _main(28, 36),
    "escape": _main(1, 53),
    "tab": _main(15, 48),
    "backspace": _main(14, 51),
    "insert": _extended(110, 0x52, 114),
    "delete": _extended(111, 0x53, 117),
    "home": _extended(102, 0x47, 115),
    "end": _extended(107, 0x4F, 119),
    "page-up": _extended(104, 0x49, 116),
    "page-down": _extended(109, 0x51, 121),
    "up": _extended(103, 0x48, 126),
    "down": _extended(108, 0x50, 125),
    "left": _extended(105, 0x4B, 123),
    "right": _extended(106, 0x4D, 124),
    "left-shift": _main(42, 56),
    "right-shift": _main(54, 60),
    "left-ctrl": _main(29, 59),
    "right-ctrl": _extended(97, 0x1D, 62),
    "left-alt": _main(56, 58),
    "right-alt": _extended(100, 0x38, 61),
}

# What a button can be set to besides a key.
RIGHT_CLICK = "right-click"
NONE = "none"


def button_action(value: str) -> str:
    """`value` as a button's action, or a `ValueError` listing them all."""
    action = value.lower()
    if action in (RIGHT_CLICK, NONE) or action in KEYS:
        return action
    raise ValueError(
        f"{value!r} is not something a button can do; use {RIGHT_CLICK}, "
        f"{NONE} or a key: {', '.join(KEYS)}"
    )
