"""What `build-small` writes: the two halves ready to print, the parts list
with the wiring table and the assembly order, and an exploded drawing."""

from __future__ import annotations

import csv
import io
from collections import Counter
from pathlib import Path

from build123d import Location, Vector

from boresight_case import drawing
from boresight_case.buildability import registry
from boresight_case.buildability.plans.small import STEPS, case
from boresight_case.config import Printer
from boresight_case.export import write_mesh
from boresight_case.small import caps, checks
from boresight_case.small.assembly import (
    CONSUMABLES,
    LEFT,
    NAME,
    RIGHT,
    SmallGun,
    SmallGunError,
    Wire,
    build,
)
from boresight_case.small.layout import PINS
from boresight_case.vendor import CONSUMABLES as CONSUMABLE_SPECS
from boresight_case.vendor import ESP32_HEADER, VENDOR

# The README gives the same notes and colours; test_docs compares them.
NOTES = (
    (
        "The two side buttons are set on the PC, in the server's settings file (\"The "
        "gun's side buttons\" in the project's main README): unset, A is a right click "
        "and B does nothing. They need firmware 0.2.0 or later, which a glued gun can "
        "still get: its setup page installs updates over Wi-Fi. Either button pressed "
        "at power-on is harmless: IO15 held low only silences the chip's own boot "
        "messages."
    ),
    (
        "To change the Wi-Fi or the token, open setup as in step 8. If the power dips "
        "while the trigger is held for 5 seconds, setup opens by itself: unplug the "
        "gun and plug it in again."
    ),
    (
        "Once the cable is soldered on, never connect a USB-serial adapter's 5 V to "
        "the board: the two supplies would feed each other."
    ),
    (
        "The trigger's GND runs through both side buttons' pins, so a bad joint there "
        "stops the trigger too."
    ),
    (
        "Instead of buying keycaps you can print them: `small-trigger-mx.stl` once, "
        "a curved trigger, and `small-side-button-mx.stl` twice. They push onto the "
        "stem of an MX switch. The trigger's tip points down and forward, and the "
        "side button's long side lies along the gun. Print the stem coupon first and "
        "set the two stem clearances from it: `clearance` does not change these "
        "caps. Try each on a loose switch: it must go on by hand, stay on, and come "
        "back up when pressed."
    ),
    (
        "Once glued, the gun is sealed: a fault, or a damaged cable, means a new pair "
        "of halves."
    ),
    (
        "The gun is not for children under 3: a keycap can be pulled off and "
        "swallowed. An older child should use it with an adult nearby, on a cable no "
        "longer than needed."
    ),
)

COLOURS = (
    "One colour: PETG, which takes the board's warmth better than PLA. For the "
    "Drifter look, use two PLA filaments (never PLA with PETG, they do not bond): "
    "start each half in wood-fill, change to glow-in-the-dark at 0.8 mm and back to "
    "wood-fill at 3.0 mm. The cut lines, the eyes and the chamfered edges then glow, "
    "for up to 15 g of glow filament a half. Glow filament wears out a brass nozzle "
    "and wood-fill can clog a 0.4 mm one: use a hardened nozzle, of the size the "
    "wood-fill's maker asks for. Keep a PLA gun out of hot cars and direct sun."
)

CAP_SETTINGS = "PETG or PLA, 4 perimeters, 100% infill, 0.12 to 0.16 mm layers"

# What the steps use that does not stay in the gun.
TOOLS = (
    ("a 5 V USB charger that gives at least 1 A"),
    (
        "to flash the board: a USB-serial adapter with 3.3 V signals and a 5 V pin, "
        "and five jumper wires"
    ),
    (
        "a soldering iron and solder, wire strippers, a multimeter and a "
        "low-temperature hot glue gun"
    ),
    ("a small file, fine sandpaper, and clamps or tape for the seam"),
)


def _bought_counts(gun: SmallGun) -> Counter:
    return Counter(b.key for b in gun.bought)


def markdown(gun: SmallGun) -> str:
    p = gun.printer
    out = [
        f"# Bill of materials: {NAME}",
        "",
        "The small gun for a child's hand: the ESP32-CAM in the nose, a Cherry "
        "MX switch with a keycap as the trigger, two more in wells on the left "
        "side as spare buttons, and a USB cable for power out of the grip. "
        "Two halves, glued. "
        f"Printed for a {' x '.join(f'{v:g}' for v in p.volume)} mm bed, "
        f"clearance {p.clearance:g} mm; the printed caps' stem clearance "
        f"{p.button_stem_clearance:g} mm (side buttons) and "
        f"{p.trigger_stem_clearance:g} mm (trigger).",
        "",
        "## Print",
        "",
        "| Part | File | Count | Material and settings |",
        "| --- | --- | --- | --- |",
    ]
    for name in (LEFT, RIGHT):
        part = gun.printed[name]
        out.append(
            f"| `{name}` | `parts/{name}.stl` | 1 | {part.material} (or PLA, below), "
            f"{part.perimeters} perimeters, {part.infill}% infill; lying on its "
            "outer side, as exported, no supports |"
        )
    for name, count in caps.COUNT.items():
        out.append(
            f"| `{name}` | `parts/{name}.stl` | {count} | optional, in place of the "
            f"keycaps: {CAP_SETTINGS}; as exported, no supports |"
        )
    out += [
        "",
        COLOURS,
        "",
        "## Buy",
        "",
        "| Part | Count | What |",
        "| --- | --- | --- |",
    ]
    counts = _bought_counts(gun)
    out += [f"| `{k}` | {n} | {VENDOR[k].spec} |" for k, n in sorted(counts.items())]
    out += ["", "No screws, nuts or bolts: the halves are glued.", "", "## Wiring", ""]
    out += wiring_table(gun)
    out += [""]
    out += [f"Plus: {CONSUMABLE_SPECS[c]}." for c in CONSUMABLES]
    out += ["", "Also needed, but not part of the gun:", ""]
    out += [f"- {t};" for t in TOOLS[:-1]] + [f"- {TOOLS[-1]}."]
    out += ["", "## Assembly order", ""]
    out += [f"{i}. {step}" for i, step in enumerate(STEPS, 1)]
    out += ["", "## Notes", ""]
    out += [f"- {n}" for n in NOTES]
    return "\n".join(out) + "\n"


def pin_text(w: Wire) -> str:
    """The pin a wire goes to. The board has three marked GND, and one of
    them is the reset on some boards: each is told by the pin before it."""
    if w.pin != "GND":
        return w.pin or "-"
    row, pin = PINS[w.name]
    return f"GND beside {ESP32_HEADER[row][pin - 2]}"


def wiring_table(gun: SmallGun) -> list[str]:
    out = ["| Wire | From | To | Pin | Cut to |", "| --- | --- | --- | --- | --- |"]
    for w in gun.wires:
        out.append(f"| {w.name} | {w.start} | {w.end} | {pin_text(w)} | {w.cut} mm |")
    return out


def csv_text(gun: SmallGun) -> str:
    buf = io.StringIO()
    out = csv.writer(buf)
    out.writerow(["kind", "name", "count", "spec"])
    for name in (LEFT, RIGHT):
        part = gun.printed[name]
        out.writerow(
            [
                "print",
                name,
                1,
                f"{part.material}, {part.perimeters} perimeters, {part.infill}% infill",
            ]
        )
    for name, count in caps.COUNT.items():
        spec = f"optional, in place of a keycap: {CAP_SETTINGS}"
        out.writerow(["print", name, count, spec])
    for k, n in sorted(_bought_counts(gun).items()):
        out.writerow(["buy", k, n, VENDOR[k].spec])
    for w in gun.wires:
        out.writerow(
            ["wire", w.name, 1, f"{w.start} to {w.end}, {pin_text(w)}, {w.cut} mm"]
        )
    for c in CONSUMABLES:
        out.writerow(["consumable", c, 1, CONSUMABLE_SPECS[c]])
    return buf.getvalue()


def exploded_svg(gun: SmallGun) -> str:
    """The halves pulled apart sideways, the parts between them."""
    apart = {LEFT: Vector(0, 70, 0), RIGHT: Vector(0, -70, 0)}
    shapes = {n: Location(apart[n]) * p.shape for n, p in gun.printed.items()}
    shapes.update({b.label: b.shape for b in gun.bought})
    labelled = [
        LEFT,
        RIGHT,
        "ESP32-CAM",
        "trigger switch",
        "button A",
        "button B",
        "cable",
    ]
    return drawing.svg(
        shapes,
        f"Boresight small gun, exploded: {NAME}",
        labelled,
        Vector(160, -220, 420),
        4.0,
    )


def build_small(printer: Printer, out: Path) -> Path:
    """Build the small gun into `out`, after every check passes."""
    gun = build(printer)
    problems = [*checks.everything(gun), *registry.run_all(case(printer))]
    if problems:
        raise SmallGunError("; ".join(p.text() for p in problems))
    out.mkdir(parents=True, exist_ok=True)
    parts = out / "parts"
    parts.mkdir(exist_ok=True)
    for name, part in gun.printed.items():
        write_mesh(part.oriented(), parts / name)
    for name, shape in caps.shapes(gun.printer).items():
        write_mesh(caps.oriented(name, shape), parts / name)
    (out / "bom.md").write_text(markdown(gun))
    (out / "bom.csv").write_text(csv_text(gun))
    (out / "exploded.svg").write_text(exploded_svg(gun))
    return out
