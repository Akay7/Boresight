"""What `build-small` writes: the two halves ready to print, the parts list
with the wiring table and the assembly order, and an exploded drawing."""

from __future__ import annotations

import csv
import io
from collections import Counter
from pathlib import Path

from build123d import Location, Vector

from boresight_case import drawing
from boresight_case.config import Printer
from boresight_case.export import write_mesh
from boresight_case.small import checks
from boresight_case.small.assembly import (
    CONSUMABLES,
    LEFT,
    NAME,
    RIGHT,
    SmallGun,
    SmallGunError,
    build,
)
from boresight_case.vendor import CONSUMABLES as CONSUMABLE_SPECS
from boresight_case.vendor import VENDOR

# The README gives the same steps, notes and colours; test_docs compares them.
ASSEMBLY_ORDER = (
    (
        "Print the fit coupon and try a switch in its 14 mm cut-out, then print "
        "both halves. If a switch is tight, file the cut-out: the clearance "
        "setting does not change it."
    ),
    (
        "Flash the ESP32-CAM through its header, before anything is soldered to "
        "it. Then release GPIO0 and power it with 5 V on its 5V pin (an "
        "adapter's 3.3 V browns out here): a new board opens its setup network, "
        "Boresight-XXXX, by itself. Join it, enter your Wi-Fi, save, and check "
        "that the stream shows."
    ),
    (
        "Push the two bare side switches into the left half from outside until "
        "their clips snap, and put their keycaps on. They cannot go in once "
        "they are wired."
    ),
    (
        "On the bench, cut the wires to the lengths in the wiring table. Solder "
        "the header ends of the trigger, button A, button B and GND 1 wires, "
        "the cable's red core to 5V and its black core to GND, and the trigger "
        "switch's two wires (trigger and GND 3). Solder on the side of each "
        "pin, not over its tip, and cut the cable's other cores back."
    ),
    (
        "Lay the board, the trigger switch with its keycap, the cable and the "
        "wires into the left half, propped so that it does not rock on the "
        "keycaps. Fill the two wells round the cable in the grip with hot glue, "
        "level with the seam: that is what holds the cable against a pull."
    ),
    (
        "Solder the loose ends to the side switches' pins, which stand up out "
        "of the open half. Button A: its own wire on one pin, GND 1 and GND 2 "
        "on the other. Button B: its own wire on one pin, GND 2 and GND 3 on "
        "the other. Be quick, and keep the iron off the plastic."
    ),
    (
        "With the cable unplugged, check with a multimeter that IO13, IO14 and "
        "IO15 each connect to GND only while their button is pressed. Nothing "
        "else tests the two side buttons."
    ),
    (
        "Close the halves dry on their pegs, plug the cable in, and check the "
        "stream and the trigger. Then unplug it, hold the trigger, plug it in "
        "and keep holding for 5 seconds: the Boresight-XXXX network must "
        "appear. That is the only way back into a sealed gun."
    ),
    (
        "Open the halves and glue the seam faces only, with 2-part epoxy: stay "
        "2 mm from the board and switch pockets, and run a thin line 1 mm from "
        "the wire and cable grooves. Close them on the pegs and clamp or tape "
        "them until the glue has cured. Tape round the grip gives small hands a "
        "better hold."
    ),
)

NOTES = (
    (
        "The two spare buttons do nothing until a firmware change gives them "
        "actions, and today's firmware refuses IO15 as a button pin. Either "
        "button pressed at power-on is harmless: IO15 held low only silences "
        "the chip's own boot messages."
    ),
    (
        "The trigger's GND runs through both side buttons' pins, so a bad joint "
        "there stops the trigger too."
    ),
    ("Once glued, the gun is sealed: a fault means a new pair of halves."),
    (
        "A child should use the gun with an adult nearby, on a cable no longer "
        "than needed."
    ),
)

COLOURS = (
    "One colour: PETG, which takes the board's warmth better than PLA. For the "
    "Drifter look, use two PLA filaments (never PLA with PETG, they do not "
    "bond): start each half in wood-fill, change to glow-in-the-dark at 0.8 mm "
    "and back to wood-fill at 3.0 mm. The cut lines, the eyes and the chamfered "
    "edges then glow, for up to 15 g of glow filament a half. Keep a PLA gun "
    "out of hot cars and direct sun."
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
        f"clearance {p.clearance:g} mm.",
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
    out += ["", "## Assembly order", ""]
    out += [f"{i}. {step}" for i, step in enumerate(ASSEMBLY_ORDER, 1)]
    out += ["", "## Notes", ""]
    out += [f"- {n}" for n in NOTES]
    return "\n".join(out) + "\n"


def wiring_table(gun: SmallGun) -> list[str]:
    out = ["| Wire | From | To | Pin | Cut to |", "| --- | --- | --- | --- | --- |"]
    for w in gun.wires:
        out.append(f"| {w.name} | {w.start} | {w.end} | {w.pin or '-'} | {w.cut} mm |")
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
    for k, n in sorted(_bought_counts(gun).items()):
        out.writerow(["buy", k, n, VENDOR[k].spec])
    for w in gun.wires:
        out.writerow(
            ["wire", w.name, 1, f"{w.start} to {w.end}, {w.pin or '-'}, {w.cut} mm"]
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
    problems = checks.everything(gun)
    if problems:
        raise SmallGunError("; ".join(p.text() for p in problems))
    out.mkdir(parents=True, exist_ok=True)
    parts = out / "parts"
    parts.mkdir(exist_ok=True)
    for name, part in gun.printed.items():
        write_mesh(part.oriented(), parts / name)
    (out / "bom.md").write_text(markdown(gun))
    (out / "bom.csv").write_text(csv_text(gun))
    (out / "exploded.svg").write_text(exploded_svg(gun))
    return out
