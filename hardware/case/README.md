# The printed gun cases

Two guns to print, both made by code:

| | [The small gun](small-gun.md) | [The modular gun](modular-gun.md) |
| --- | --- | --- |
| Can it be built? | **Yes.** Checked on the model, not printed yet | **No, not yet.** It has known faults |
| For | A child's hand, or any small one | An adult's hand |
| Board | ESP32-CAM | ESP32-CAM or Raspberry Pi Zero 2 W |
| Power | A USB cable | AA, AAA or 18650 cells, or a USB cable |
| Held together by | Glue: once closed, it does not open | Steel bolts: it comes apart with one hex key |
| Buttons | A trigger and two side buttons | A trigger; Start and Select with a Pi |
| Size | 127 mm long, 36 mm wide | Longer, with one, two or no barrels |

To build the small gun:

1. Print the fit coupon and [set the clearance](#setting-the-clearance).
2. Follow [its guide](small-gun.md#build-it), from printing to gluing.
3. Set up the board and play: [Aim with an ESP32-CAM](../../docs/esp32-cam.md).

**Neither gun has been printed.** A computer checks every part for bed fit,
support-free printing, interference with its neighbours and with every bought
part, the antennas and the camera's view. Every size of a bought part is from a
datasheet or a typical listing until someone measures it
(`src/boresight_case/vendor.py` says which). Each guide ends with a list of
what only a printed gun can confirm.

## The commands

You need them only to change a gun or its clearance:
[the files are also made by CI](#printing).

    cd hardware/case
    uv sync
    uv run boresight-case coupon --out dist               # the fit coupon first
    uv run boresight-case build-small --out dist          # the small gun
    uv run boresight-case build my-gun.toml --out dist    # one modular gun
    uv run boresight-case build --all --out dist          # every shipped one
    uv run pytest -q                                      # the checks

## What can be built today

**The small gun can be built. Do not print or wire the modular gun yet, in
any version.** Independent reviews on 2026-12-25 found that it cannot be
put together from these files and instructions: two of the hub's sockets
miss its board, the battery holders' wires have no way past a wall, and
some leads are too short to plug in. The full list is in
[the plan for the build checks](../../openspec/changes/archive/2026-12-25-add-case-buildability-checks/design.md),
and the faults will be fixed in a change of their own. Every faulty gun's
parts list opens with its faults, and one command checks a gun of your own:

    uv run boresight-case check my-gun.toml               # one gun
    uv run boresight-case check --small                   # the small gun
    uv run boresight-case check --all                     # every shipped one

It follows the build steps on the model and marks each problem as known or
new. It then measures the room the finished gun leaves its user, against
what each use needs:

- the camera's view, in degrees to spare each way;
- a finger on the small gun's trigger, 15 mm thick and 2 mm to spare: the
  mean finger of children aged 3 to 10;
- a 20 mm thumb on each side button, pressing only that one;
- the USB cable's way through the small gun, and a plug in the 18650
  drawer's port;
- the small gun's front sight, seen through the notch in its hammer;
- the way out for the light of the small gun's red and white LEDs.

`check --small my-printer.toml` checks the small gun at your printer's
clearance. What it cannot judge is on the checklist in [REVIEW.md](REVIEW.md).

Three things in the sections on the modular gun can damage hardware:

- **Never touch a drive line to the 5 V test pin** while the board is
  connected. That line is also a 3.3 V input of the Pi or the ESP32-CAM.
- **Never have cells switched on while a Pi is on a USB host cable:**
  they feed current into the host.
- **Mark which battery contact is positive before you wire anything.** No
  part is marked yet, a drawer wired the other way round reverses the
  supply, and the drawers have no fuse. A loose drawer's two contacts must
  not touch metal.

## Printing

Print the fit coupon first and [set the clearance](#setting-the-clearance)
from it. Then build and print the gun.

Parts are exported already lying in their print orientation: drop them in
the slicer and do not rotate them. Every part fits a 180 x 180 x 180 mm
bed (set another in `[printer] volume`, and the build refuses any part
that does not fit). Every part is meant to print without support, so turn
supports off, but some parts of the modular gun do not print cleanly that
way yet.

| Parts | Material | Settings |
| --- | --- | --- |
| Trigger housing, blade, plunger, switch plates | PETG | 4 perimeters, 40-60% infill |
| Receiver, barrels, grip, rear cap | PLA or PETG (PETG if it may get warm) | 4 perimeters, 25-30% infill |
| Kits, hub, carriers, drawers, spacers | PLA or PETG | 2-4 perimeters, 20-40% infill |
| Covers and accents | PLA or PETG | 3 perimeters, 15-20% infill |

The bill of materials (`bom.md`) gives each part's settings, and every
lead's plugs, pins and length. Use a 0.4 mm nozzle and 0.2 mm layers.

**Without Python.** CI builds every shipped configuration, the small gun
and the fit coupon (`coupon/`) on each push
and keeps them as one downloadable artifact, `case`: open the
repository's Actions tab, pick a run of the CI workflow and download it.
It is a parts library: `parts/` holds every distinct part's STL and 3MF
once, `step/` their STEP files, `interface/` the skin interface, and
`configurations/<name>/` each configuration's bill of materials (which
names the files in `parts/` to print) and exploded view. Configurations
are named board, drawer, mechanism and switch, and style, then whatever
differs from one barrel, no feedback and no buttons, like
`esp32-cam_aa_bolt-mx_minimal` or `pi-cm3_18650_button-microswitch_blaster_long_lra`.

With Python and uv:

    uv run boresight-case build my-gun.toml --out dist
    uv run boresight-case build --all --out dist
    uv run boresight-case coupon --out dist

### Setting the clearance

The clearance is the gap left round every part that slides or drops into
another. The coupon finds the right one for your printer. It is one file
for every gun and board, under 10 g:

1. Build it, and print `dist/coupon/coupon.stl` in the filament and with
   the settings you will use for the gun. A coupon in PLA says little
   about a gun in PETG.

       uv run boresight-case coupon --out dist

2. Push the square peg into each of the five square sockets, and count
   the dots by the one it slides into without wobbling:

   | Dots | `clearance` |
   | --- | --- |
   | 1 | 0.15 |
   | 2 | 0.20 |
   | 3 | 0.25, the default |
   | 4 | 0.30 |
   | 5 | 0.35 |

3. With 3 dots there is nothing to set. Otherwise put the number in a
   file, such as `my-printer.toml` for the small gun. For a modular gun,
   add the same lines to its `my-gun.toml`:

       [printer]
       clearance = 0.30

4. Build the gun with that file, and print the parts it writes:

       uv run boresight-case build-small my-printer.toml --out dist

The other pieces are checks:

- **Your board.** The ESP32-CAM drops through its frame, and its camera
  through the hole beside it. The Pi Zero 2 W drops onto all four pegs
  of its frame and lies flat. If yours does not go in, set a larger
  `clearance`. Without the frames, measure: at the default clearance the
  ESP32-CAM may be up to 27.8 x 40.9 mm and its camera's body 8.9 mm
  square, with a ring round the lens up to 8.5 mm across.
- **The switch.** An MX switch snaps into the 14 mm hole. If it is tight,
  file the gun's holes: `clearance` does not change them.
- **The nut pockets**, for the modular gun: the one that grips an M3 nut
  without forcing it gives `interference`, also in `[printer]` (1 dot 0, 2
  dots 0.05, the default, 3 dots 0.10).
- **The tab** slides into the slot in the plate's edge.
- **The round pegs** go in one of a Pi's mounting holes (1 dot 0.00 mm to
  5 dots 0.20 mm), and show how thick your printer makes a peg. They set
  nothing: the gun's four pegs must enter the Pi together, so they use
  `clearance` too.

### Setting the stem clearance

Only for the small gun's printed trigger and side buttons. They grip a
switch's moulded stem, so they need a much smaller gap than `clearance`, and
have two settings of their own. The `coupon` command also writes
`dist/coupon/stem-coupon.stl`, a small print with the caps' own posts on it:

1. Print it as exported, in the caps' filament and with their settings:
   0.12 to 0.16 mm layers, 100% infill, no supports.
2. Push a loose MX switch, its stem first, onto the posts. On the flat
   strip the switch's pins go toward the dots; on the bar, toward either end
   of it.
3. On each strip take the post with the fewest dots that goes on by hand.
   Lift the switch: the strip must hang from it.

   | Dots | Stem clearance |
   | --- | --- |
   | 1 | 0.00 |
   | 2 | 0.05, the default |
   | 3 | 0.10 |
   | 4 | 0.15 |
   | 5 | 0.20 |

4. Put both numbers in `my-printer.toml`, and build the small gun with it:

       [printer]
       button_stem_clearance = 0.05   # the flat strip, posts up
       trigger_stem_clearance = 0.10  # the bar, posts out of its side

The halves do not change with these: print only the caps again.
