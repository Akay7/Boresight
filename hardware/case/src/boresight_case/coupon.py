"""The fit coupon: one quick print to tune the clearance before the gun.

`coupon` is one file for every gun and board: four small pieces, printed
flat together.

- The sockets: five square sockets, the module joint's fit at clearances
  0.15, 0.20, 0.25, 0.30 and 0.35 mm, marked by 1 to 5 dots; three M3 nut
  pockets at press fits 0.00, 0.05 and 0.10 mm (1 to 3 dots); the MX
  cut-out in its 1.5 mm web; and a slot a carrier plate's 2 mm edge slides
  in, at the default clearance.
- The pegs: a square tenon to try in each socket; pegs for a Raspberry
  Pi's 2.75 mm mounting hole at clearances 0.00, 0.05, 0.10, 0.15 and
  0.20 mm (1 to 5 dots, tighter than the sockets with the same dots); and a
  2 mm tab to slide into the slot.
- The ESP32-CAM's frame: the board drops through it. It is as wide and as
  long as the small gun's pocket, with a square hole for the camera.
- The Pi Zero 2 W's frame: the gun's four pegs for it, where the gun has
  them. The Pi should drop onto all four and lie flat.

Print it in the filament and with the settings you will use for the gun.

Push the tenon into each socket: the clearance of the one it slides into
without play is the printer's. Set `clearance` in `[printer]` to it. The
nut pocket that holds a nut without forcing gives `interference`.
The round pegs set nothing: they show how thick the printer makes a peg.
The gun's own Pi pegs use `clearance`, as all four must enter together.

`stem-coupon` is a second, smaller file, only for the small gun's printed
trigger and side buttons. Its two strips have the caps' own posts, five on
each, at stem clearances 0.00, 0.05, 0.10, 0.15 and 0.20 mm (1 to 5 dots).
Print it with the settings of the caps: 0.12 to 0.16 mm layers, 100% infill.

- The flat strip, its posts up, prints as the side button does: it gives
  `button_stem_clearance`.
- The bar, its posts out of one side, prints as the trigger does: it gives
  `trigger_stem_clearance`.

Push a loose MX switch onto each post, the switch's pins toward the dots on
the flat strip and toward either end of the bar. Take the post with the
fewest dots that goes on by hand, and check that the strip then hangs from
the switch without falling off.

The board frames are made at the current setting. A board that does not go
in needs a larger `clearance`.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from build123d import Location, Part

from boresight_case.config import Printer
from boresight_case.geom import Z, box, cylinder, hexagon_prism, union
from boresight_case.interfaces import Fit
from boresight_case.joints import pi_pegs
from boresight_case.model import PLA_OR_PETG, Printed
from boresight_case.small import caps
from boresight_case.vendor import (
    ESP32_H,
    ESP32_W,
    M3_NUT_AF,
    MX_CUTOUT,
    OV2640_BODY,
    PI_HOLE_D,
    PI_HOLES,
)

CLEARANCES = (0.15, 0.20, 0.25, 0.30, 0.35)
# Tighter than the sockets: a real Pi still went onto a 0.15 mm peg.
PEG_CLEARANCES = (0.0, 0.05, 0.10, 0.15, 0.20)
INTERFERENCES = (0.0, 0.05, 0.10)
STEM_CLEARANCES = (0.0, 0.05, 0.10, 0.15, 0.20)
# A switch pressed onto one post reaches 7.8 mm from it: clear of the next.
STEM_PITCH = 12.0
TENON = 6.0
PITCH = 11.0
# PLA's density, for the filament estimate.
PLA_G_PER_MM3 = 1.24e-3


def _dots(x: float, y: float, n: int, z: float) -> Part:
    return union(
        cylinder((x + k * 1.6 - (n - 1) * 0.8, y, z), Z, 0.5, 0.6) for k in range(n)
    )


def sockets() -> Part:
    t = 2.4
    width = PITCH * len(CLEARANCES) + 32
    plate = box(0, width, 0, 26, 0, t)
    cuts, dots = [], []
    for i, c in enumerate(CLEARANCES):
        x = 6 + i * PITCH + TENON / 2
        s = TENON / 2 + c
        cuts.append(box(x - s, x + s, 4 - 0.01, 4 + TENON + 2 * c, -1, t + 1))
        dots.append(_dots(x, 1.6, i + 1, t))
    for i, k in enumerate(INTERFERENCES):
        x = 6 + i * PITCH + TENON / 2
        cuts.append(hexagon_prism((x, 18.0, t / 2 + 0.6), Z, M3_NUT_AF - 2 * k, t))
        cuts.append(cylinder((x, 18.0, -1), Z, 1.7, t + 2))
        dots.append(_dots(x, 24.0, i + 1, t))
    # The MX cut-out, past the last socket: 14 mm through a 1.5 mm web.
    mx_x = 6 + len(CLEARANCES) * PITCH + 8
    cuts.append(
        box(mx_x - MX_CUTOUT / 2, mx_x + MX_CUTOUT / 2, 4, 4 + MX_CUTOUT, -1, t + 1)
    )
    cuts.append(box(mx_x - 8, mx_x + 8, 3, 5 + MX_CUTOUT, 1.5, t + 1))
    # The carrier slot: a 2 mm plate's edge at the default clearance.
    slot_x = width - 6
    cuts.append(box(slot_x - 1.25, slot_x + 1.25, 12, 26.01, -1, t + 1))
    return plate - union(cuts) + union(dots)


def pegs() -> Part:
    t = 1.6
    width = PITCH * len(PEG_CLEARANCES) + 20
    plate = box(0, width, 0, 16, 0, t)
    tenon = box(4, 4 + TENON, 4, 4 + TENON, t - 0.01, t + 5.0)
    holes = []
    dots = []
    for i, c in enumerate(PEG_CLEARANCES):
        x = 16 + i * PITCH
        holes.append(cylinder((x, 10, t - 0.01), Z, PI_HOLE_D / 2 - c, 4.0))
        dots.append(_dots(x, 3.0, i + 1, t))
    # A tab as thick as a carrier plate, to slide into the slot.
    tab = box(width - 9, width - 3, 2, 14, t - 0.01, t + 2.0)
    return plate + tenon + union(holes) + union(dots) + tab


def esp32_frame(fit: Fit) -> Part:
    """A ring round the ESP32-CAM's outline, and a tab with a hole for its
    camera's body."""
    t, rim = 1.6, 2.0
    c = fit.clearance
    w, h = ESP32_W / 2 + c, ESP32_H / 2 + c
    ring = box(-w - rim, w + rim, -h - rim, h + rim, 0, t) - box(
        -w, w, -h, h, -1, t + 1
    )
    s = OV2640_BODY / 2 + c
    x = w + rim + s
    tab = box(w + 0.01, x + s + rim, -s - rim, s + rim, 0, t)
    return ring + tab - box(x - s, x + s, -s, s, -1, t + 1)


def pi_frame(fit: Fit) -> Part:
    """The Pi sled's own four pegs and standoffs, on a light I-shaped base."""
    t, half = 1.6, 2.0
    xs = sorted({x for x, _ in PI_HOLES})
    ys = sorted({y for _, y in PI_HOLES})
    ends = [box(x - half, x + half, ys[0] - half, ys[1] + half, 0, t) for x in xs]
    mid = sum(ys) / 2
    spine = box(xs[0], xs[1], mid - half, mid + half, 0, t)
    pegs = [
        replace(p, base=(x, y, t - 0.01), axis=Z).peg(fit)
        for p, (x, y) in zip(pi_pegs(), PI_HOLES, strict=True)
    ]
    return union([*ends, spine, *pegs])


def coupon_shape(fit: Fit) -> Part:
    """The four pieces side by side on the bed, 4 mm apart."""
    gap = 4.0
    placed: list[Part] = []

    def put(piece: Part, x: float, y: float) -> tuple[float, float]:
        """`piece` with its corner at (x, y); returns its far corner."""
        b = piece.bounding_box()
        placed.append(Location((x - b.min.X, y - b.min.Y, 0)) * piece)
        return x + b.size.X, y + b.size.Y

    right, y = put(sockets(), 0, 0)
    _, y = put(pegs(), 0, y + gap)
    _, top = put(esp32_frame(fit), right + gap, 0)
    put(pi_frame(fit), 0, max(y, top) + gap)
    return union(placed)


def coupon_parts(fit: Fit | None = None) -> list[Printed]:
    return [
        Printed(
            "coupon",
            coupon_shape(fit or Fit()),
            Z,
            "coupon",
            kind="coupon",
            material=PLA_OR_PETG,
            perimeters=3,
            infill=20,
        )
    ]


def button_stems() -> Part:
    """Posts as the side button prints them: up from a strip."""
    top = caps.BODY_X + 2.5
    strip = union(
        Location((i * STEM_PITCH, 0, 0), (0, 90, 0))
        * caps.with_stem(box(caps.BODY_X, top, -5, 11.5, -6.01, 6.01), c)
        for i, c in enumerate(STEM_CLEARANCES)
    )
    dots = [
        _dots(i * STEM_PITCH, 9.7, i + 1, -caps.BODY_X)
        for i in range(len(STEM_CLEARANCES))
    ]
    return Location((0, 0, top)) * (strip + union(dots))


def trigger_stems() -> Part:
    """Posts as the trigger prints them: out of a bar's side, as high as it."""
    half = caps.BLADE_W / 2
    end = caps.BODY_X + 5.0
    bar = union(
        Location((i * STEM_PITCH, 0, 0), (0, 0, 90))
        * caps.with_stem(box(caps.BODY_X, end, -6.01, 6.01, -half, half), c)
        for i, c in enumerate(STEM_CLEARANCES)
    )
    dots = [
        _dots(i * STEM_PITCH, end - 2.0, i + 1, half)
        for i in range(len(STEM_CLEARANCES))
    ]
    return Location((0, 0, half)) * (bar + union(dots))


def stem_shape() -> Part:
    """The two strips side by side on the bed."""
    bar = trigger_stems()
    gap = button_stems().bounding_box().max.Y + 4.0 - bar.bounding_box().min.Y
    return button_stems() + Location((0, gap, 0)) * bar


def stem_parts() -> list[Printed]:
    """The small gun's caps only, so it is a print of its own."""
    return [
        Printed(
            "stem-coupon",
            stem_shape(),
            Z,
            "coupon",
            kind="coupon",
            material=PLA_OR_PETG,
            perimeters=4,
            infill=100,
        )
    ]


def filament_grams() -> float:
    """An upper bound: the parts' solid volume, as if printed 100% full."""
    return sum(p.shape.volume for p in coupon_parts()) * PLA_G_PER_MM3


def build_coupon(printer: Printer, out: Path) -> Path:
    from boresight_case.export import write_mesh

    d = out / "coupon"
    d.mkdir(parents=True, exist_ok=True)
    for p in [*coupon_parts(Fit.of(printer)), *stem_parts()]:
        write_mesh(p.oriented(), d / p.name)
    (d / "README.md").write_text(
        __doc__.strip() + f"\n\nCurrent setting: clearance {printer.clearance:g} mm, "
        f"interference {printer.interference:g} mm, button_stem_clearance "
        f"{printer.button_stem_clearance:g} mm, trigger_stem_clearance "
        f"{printer.trigger_stem_clearance:g} mm.\n"
    )
    return d
