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

ASSEMBLY_ORDER = (
    "Flash the ESP32-CAM through its header with the USB-serial programmer, "
    "before anything is soldered to it.",
    "Cut the wires to the lengths in the wiring table and solder them: the "
    "GND chain through the switches first, then the board's pins, then the "
    "cable's red core to 5V and its black core to GND. Cut the cable's other "
    "cores back.",
    "Lay everything into the left half: the board in its pocket, the trigger "
    "switch in its cut-out with the keycap on, the buttons in their pockets "
    "with their stems through the side, each wire in its groove and the "
    "cable in its zigzag.",
    "Close the halves dry on their pegs and power the gun. Check that the "
    "stream shows, the trigger fires, and setup opens when you hold the "
    "trigger while you plug the cable in.",
    "Open the halves, put glue on the seam faces only (keep it 2 mm from every "
    "pocket), close them on the pegs and tape or clamp them until the glue "
    "has cured. Wrap the grip in tape if you like.",
)

NOTES = (
    "The two spare buttons are wired to IO14 and IO15 and do nothing until a "
    "firmware change gives them actions. Today's firmware also refuses IO15 "
    "as a button pin. Either button pressed at power-on is harmless.",
    "Once glued, the gun is sealed. Run the dry test before the glue.",
    "A child should use the gun with an adult nearby, on a cable no longer "
    "than needed.",
)


def _bought_counts(gun: SmallGun) -> Counter:
    return Counter(b.key for b in gun.bought)


def markdown(gun: SmallGun) -> str:
    p = gun.printer
    out = [
        f"# Bill of materials: {NAME}",
        "",
        "The small gun for a child's hand: the ESP32-CAM in the nose, a Cherry "
        "MX switch with a keycap as the trigger, two spare buttons on the left "
        "side and a USB cable for power out of the grip. Two halves, glued. "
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
            f"| `{name}` | `parts/{name}.stl` | 1 | {part.material} recommended, "
            f"{part.perimeters} perimeters, {part.infill}% infill; lying on its "
            "outer side, as exported, no supports |"
        )
    out += [
        "",
        "For the Drifter look, start each half in a wood-fill filament and "
        "change to a glow-in-the-dark one at 0.8 mm: the faces print in the "
        "first, the cut lines, the eyes and the chamfered edges show the second.",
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
