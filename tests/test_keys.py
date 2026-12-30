"""The key names a gun's button can be set to, and their codes."""

from __future__ import annotations

import string

import pytest

from boresight.keys import KEYS, NONE, RIGHT_CLICK, button_action

# Where Linux's own name for a key is not just ours in capitals.
LINUX_NAMES = {
    "escape": "ESC",
    "page-up": "PAGEUP",
    "page-down": "PAGEDOWN",
}

EXPECTED = {
    *string.ascii_lowercase,
    *string.digits,
    *(f"f{number}" for number in range(1, 13)),
    *("space", "enter", "escape", "tab", "backspace", "insert", "delete"),
    *("home", "end", "page-up", "page-down", "up", "down", "left", "right"),
    *(
        f"{side}-{key}"
        for side in ("left", "right")
        for key in ("shift", "ctrl", "alt")
    ),
}


def test_every_promised_key_is_there_and_no_other() -> None:
    assert set(KEYS) == EXPECTED


def test_no_code_is_used_twice_on_a_platform() -> None:
    for codes in (
        [key.linux for key in KEYS.values()],
        [(key.windows, key.extended) for key in KEYS.values()],
        [key.mac for key in KEYS.values()],
    ):
        assert len(set(codes)) == len(codes)


@pytest.mark.parametrize("name", sorted(KEYS))
def test_linux_codes_are_the_kernels(name: str) -> None:
    ecodes = pytest.importorskip("evdev", reason="needs evdev (Linux)").ecodes
    linux_name = LINUX_NAMES.get(name, name.replace("-", "").upper())
    assert KEYS[name].linux == getattr(ecodes, f"KEY_{linux_name}")


@pytest.mark.parametrize("name", [RIGHT_CLICK, NONE, *KEYS])
def test_every_action_is_taken_in_any_letter_case(name: str) -> None:
    assert button_action(name) == button_action(name.upper()) == name


def test_an_unknown_action_lists_the_choices() -> None:
    with pytest.raises(ValueError, match="spcae") as raised:
        button_action("spcae")
    for choice in (RIGHT_CLICK, NONE, "space", "left-shift"):
        assert choice in str(raised.value)
