"""Parts that may overlap in the model, why, and by how much at most.

Without a limit, "these two may touch" would excuse any mistake between
them. A pair that is allowed (`Module.fit`) but has no line here gets
`DEFAULT`.
"""

from __future__ import annotations

from fnmatch import fnmatchcase

DEFAULT = 3.0  # mm^3

# (one part, the other, why, mm^3). Patterns; either order.
LIMITS: tuple[tuple[str, str, str, float], ...] = (
    # Plugs engulf their pins, and sit in their ports.
    ("Pi signal plug", "Pi Zero 2 W", "plug on its pins", 270.0),
    ("HDMI plug", "Pi Zero 2 W", "plug in its port", 240.0),
    ("USB plug", "Pi Zero 2 W", "plug in its port", 110.0),
    ("power plug", "Pi Zero 2 W", "plug in its port", 110.0),
    ("* plug", "ESP32-CAM", "plug on its pins", 60.0),
    # Parts soldered through a board, and boards on their bosses.
    ("hub perfboard", "power switch", "legs through the board", 110.0),
    ("hub perfboard", "hub", "pegs through the board", 85.0),
    ("* button", "* perfboard", "legs through the board", 40.0),
    ("BOOT button", "debug board", "legs through the board", 40.0),
    ("debug socket", "debug board", "legs through the board", 30.0),
    ("button perfboard", "button-panel", "peg through the board", 15.0),
    ("*screw*", "*perfboard", "screw through the board", 15.0),
    ("*screw", "* driver", "screw through the board", 50.0),
    ("*screw", "* module", "screw through the board", 50.0),
    ("*screw", "debug board", "screw through the board", 30.0),
    # Springs on their spigots, a holder past its lips, a camera on its board.
    ("return spring", "*", "spring on a spigot", 35.0),
    ("cell holder", "drawer-*", "pressed past the lips", 60.0),
    ("camera", "ESP32-CAM", "folded over the card slot", 10.0),
    ("vibration motor", "feedback-vibration", "press fit in its ring", 5.0),
    # The small gun.
    ("cable", "small-left", "press fit in its groove", 40.0),
    ("cable", "small-right", "press fit in its groove", 10.0),
    ("ESP32-CAM", "small-left", "squeezed by the slot's ridges", 0.5),
    ("ESP32-CAM", "small-right", "squeezed by the slot's ridges", 0.5),
    ("keycap*", "button ?", "keycap on its stem", 170.0),
    ("keycap*", "trigger switch", "keycap on its stem", 170.0),
)


def limit(a: str, b: str) -> float:
    """How far two parts that may touch may overlap, in mm^3."""
    found = [
        most
        for x, y, _, most in LIMITS
        if (fnmatchcase(a, x) and fnmatchcase(b, y))
        or (fnmatchcase(b, x) and fnmatchcase(a, y))
    ]
    return max(found, default=DEFAULT)
