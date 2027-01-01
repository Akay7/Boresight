# Design

## Context

The case project (`hardware/case`, build123d with manifold3d checks) builds
the modular gun out of bones joined at ports, rails, carriers and covers,
held by M3 through-bolts. None of that suits the small gun (see
proposal.md, Why), but its lower layers do. The small gun reuses:
- `geom`, the solid helpers and teardrops;
- `mesh` and `checks`, for bed fit, overhangs, interference and overlaps;
- `model`, for the `Printed`, `Bought` and `Module` types;
- `vendor`, which already models the ESP32-CAM with its header and antenna
  box, the OV2640 with its view angles, and the MX switch with its 14 mm
  cut-out and 4 mm travel;
- `Printer`, for the bed and clearance;
- `export.write_mesh`.

The firmware reads the trigger on IO13 against GND with the internal
pull-up. Holding the trigger at boot opens setup. Only IO13 and IO14 are
accepted as button pins, and no button other than the trigger has an
action yet.

## Goals / Non-Goals

**Goals:**
- one fixed design, with no configuration options except the printer
  settings;
- two printed parts;
- every wire laid into an open groove, never threaded through a hole;
- an order of assembly that is checked on the model, not only written;
- everything held by the closed, glued halves.

**Non-Goals:**
- **Styles, covers or skins:** the halves are the outside.
- **Other boards:** the Pi doesn't fit and isn't wanted here.
- **Batteries.**
- **A size option:** it's one child size.
- **A status-LED window or a flashing socket:**
  - the board is flashed before assembly and updated over the air;
  - setup is reached by holding the trigger at boot.
- **Opening the gun again:** it is sealed once glued.
- **Actions for the spare buttons:** these need a later firmware and
  server change.

## Decisions

### Its own package, beside the modular case
The code goes in `boresight_case.small`:
- `layout`: every dimension, in one place;
- `body`: the two halves;
- `assembly`: the bought parts placed and the wire paths;
- `checks`: the hand, travel, antenna and wire checks;
- `output`: the files written, with the parts list, wiring table and assembly order.

The modular `Assembly`, `Config`, `bom` and `catalog` are built around
bones, kits, drawers and bolts. Bending them to cover a two-part gun would
add a branch to every function. A sibling package that reuses only the
geometry, checks and vendor layers keeps both designs simple.

*Alternative:* a `model = "small"` key in `Config`. This was rejected because
almost every existing key (power, mechanism, barrels, style, feedback)
would mean nothing for it.

### Layout (x forward, y left, z up, in mm; seam on y = 0)

**Overall:** about 110–128 long and 90–105 tall, depending on the look, and
33 wide everywhere (33.9 over the side keycaps). Each half lies flat on its side to print, so the gun
is one thickness throughout, and the 27 mm board sets it.

**Nose:**
- The ESP32-CAM stands upright with its camera face forward. It is turned
  so the SD and camera end is at the top and the antenna at the bottom, as
  in the modular nose.
- The board's back is at x 0 and its top 3.5 mm under the top face. It
  spans the seam, 13.5 mm into each half.
- Because the board is 40.5 mm tall, the nose comes down below the frame
  as a chin in front of the trigger.
- The lens looks out through a hole in the front wall, its front 1 mm
  behind the nose: a camera that sits a little askew still sees no plastic,
  up to 15° beyond its view each way. Half the hole is in each half, so
  each half prints a notch that opens upward.

**Wiring bay:** behind the board, x −14 to 0. It holds the header pins
(2.5 mm of plastic and 6 mm of pin) and the solder joints at the pin tips.

**Frame:** behind the bay, about 26 tall, out to the grip's back at about
x −75.

**Grip:**
- Hangs about 15° back from the frame. It is 21 mm deep by 33 mm wide,
  near an oval across. From the seam each half curves in at an 18 mm
  radius to 45°, the most that prints without support, and goes on at that
  to a flat strip 6 mm wide on the bed. Its girth is 94.9 mm measured on
  the model, and its length 67.7 mm.
- The other edges have 2 mm chamfers. The trigger guard's bar is at least
  8 mm deep, so it keeps a flat face.
- The trigger switch sits in a boss at the top of the grip's front, a
  little ahead of the grip's front line, which keeps the reach at 42–50 mm
  with the shallow grip.

**Trigger:**
- The MX switch sits in the grip's front boss at finger height, at
  z −36.
- Its keycap face is at about x −35, which makes the reach 45.6 mm.
- The switch is about 30 mm from the antenna.
- The chin and the grip leave a 25 mm gap for the finger.

**Spare buttons:**
- Two more MX switches, each with a standard 1u keycap, on the left side of
  the frame at x −62.5 and −40 and z −12.5. That is about 15 and 38 mm
  forward of the grip's back and 13.5 mm above the grip.
- Each keycap sits in a well 19.8 mm square, 0.9 mm wider than the cap on
  each side whatever the printer's clearance is: a cap rocks on its stem,
  and the well's mouth is the print's first layers, which spread. The
  well's floor is 0.5 mm below the pressed cap's skirt. A cap 17.4 mm above the plate stands 2.2 mm out, which makes the
  gun 36 mm wide there and 34 mm elsewhere.
- Printed caps can take the keycaps' place (`small/caps.py`): a trigger blade
  5.6 mm wide that prints on its side, flush with its boss, and a 16 × 14 mm
  side button that prints on its face. Neither has a skirt round the housing:
  each starts 0.5 mm above the housing's top when pressed. Only the boss,
  5.2 × 5.6 mm, goes into the switch: a plain one takes 5.5 × 7.2, a box
  switch (a wall round its cross) 6 × 6. Its slots have a bevelled mouth and
  are wider than the stem's arms by a stem clearance of their own, not
  `clearance`: they grip a moulded part, and need about 0.05 mm a side. There
  are two settings, as the button's slots print upright and the trigger's
  lying down. A second coupon has both kinds of post at five clearances.
- The switch's plate is 1.5 mm of the left half, right at the seam. The
  switch's body and pins lie wholly in a pocket in the right
  half, and the wires come to the pins inside that pocket.

Each figure above is a target the checks hold to the spec's limits. They
are not hard-coded results.

### Looks
The outline is free, because a flat slab prints without support whatever
its outline. The insides set only the limits:
- nothing in the camera's view;
- the reach;
- the girth;
- the envelope.

Decoration is lines cut 0.8 mm into the outer faces, at least 1 mm wide.
A filament change at 0.8 mm, and a change back at 3.0 mm, shows the second
colour in the lines and the chamfers. Without the change back, about 96%
of each half would print in the second filament.

**The chosen look is Drifter, softened:** a wild west revolver with alien
details. Its 1:1 sketch, with the outline paths in mm, is `sketches/drifter.html`
in this change.
- **The wild west parts:**
  - a fluted cylinder over the board;
  - a front sight: a ramp up to a blade 4 mm wide and 11 mm tall on the
    seam, just above the hammer so that a level eye sees it, with 45° sides so that each half prints it without support;
  - a lug under the camera;
  - a claw hammer, with a notch 6 mm wide and 3 mm deep in its top as the
    rear sight, half in each half, so it prints open upward;
  - a rounded heel on the grip.
- **The alien details:**
  - low vertebra bumps along the top;
  - veins through the grip;
  - two oval eyes.
- **How it prints:** wood-fill PLA for the faces, glow-in-the-dark PLA
  from 0.8 to 3.0 mm, which shows in the lines, the eyes and the chamfers,
  then wood-fill again. Both must be PLA: PLA and PETG do not bond.
- **Softened for small hands:**
  - no tip or corner on the outline is rounded less than 4 mm;
  - the vertebrae are smooth, with no notch between them;
  - the chamfers are 2 mm, and the grip is rounded.
- **Size:** 126.5 long by 104.7 tall, with a reach of 45.6 mm.
- **The grip differs from the sketch:** it is slimmer (21 mm deep, not
  about 30). The sketch's grip measured about 113 mm round, past the
  100 mm limit.

The other looks (Pebble, Scrapper, Revenant, Nightside) are not built.

### How the outline is made
The outline path is sampled into points, then rounded with 2D offsets of
4 mm (closing then opening; 3 mm for inside corners). That guarantees the
4 mm minimum round, and gives the chamfer arcs it can follow.

OCC cannot chamfer the raw Bezier outline more than 1 mm, and it cannot
taper-extrude it at all. After rounding, the bed edges take a uniform 3 mm
chamfer. A lofted cut on each side then takes the grip's straight front
and back to its round, and blends into the plain chamfer at both ends.

### Printed on the outer side, seam up
Each half lies on its flat outer side. Its pockets, grooves and peg holes
open upward from the seam face. The two keycap wells open onto the bed;
they narrow by two short ledges with a 45° slope between, so they need no
support. Each
edge on the bed has a 45° chamfer.

*Alternative:* printing on the seam face, so the outside is the top surface.
This was rejected because every pocket would then be a roof over air.

The cost is flat sides, which suit a toy blaster.

### Joined by glue; pegs only line the halves up
- **Glue:** 2-part epoxy, on the seam faces only. Super glue is out: its
  fumes can haze the camera's lens and foul the switches in a sealed gun.
  It stays 2 mm from the board and switch pockets and
  1 mm from the wire and cable grooves. The strips beside the cable in the
  trigger guard are 2.25 mm wide, so each keeps a 1.25 mm glue line.
- **Tape:** optional grip or electrical tape round the grip. It holds the
  halves while the glue cures and gives small hands a better grip.
- **Pegs:** three 3 mm pegs on the right half (rising in print) go into
  clearance holes in the left half. They locate the halves and hold
  nothing.

This is the user's explicit choice for this gun. The modular case keeps
its steel-only rule.

*Alternatives:* M3 screws with nuts, a push-in pocket for the board, and
mid-print embedding. All three were offered and declined.

### Pockets that hold each part on every side
**The board:** the board and camera pocket is split evenly between the
halves. Slots take the board's edges at its clearance, and the front parts
are trapped behind the front wall.

**The MX switch:**
- Its 14 mm cut-out is two 7×14 notches, one in each half, in a 1.5 mm
  lip at the plate thickness MX switches are made for.
- The switch is turned so its clips face ±y, so each clip lies wholly in
  one half.
- A press bears on the lip's edges.

**The side switches:**
- Each is held like the trigger: its housing rests on a 1.5 mm plate round
  a 14 mm cut-out, and its clips catch behind the plate.
- Toward the outside, the well and the hole for the housing open onto the
  bed when the half prints. So the housing rests on a ledge 1.3 mm wide,
  which prints as a short overhang off the wall; the spec allows ledges up
  to 1.5 mm.
- It goes in from outside, before it is wired: a wired switch cannot
  pass the cut-out with its wires joined to the board and the other
  switches. Its pins stand 7 mm out of the left half's seam face, where
  its wires are soldered in place.
- Between that ledge and the keycap's well (19.8 mm) are a 45° slope and
  the well's floor, a second ledge under 1.5 mm wide. One ledge for both
  would be too wide to print, and one long slope would touch the pressed
  keycap.

All these fits come from `Printer.clearance`.

### Wires laid in grooves, closed into tubes by the other half
- **The grooves:** each wire, or bundle, has a U-groove wholly in the left
  half, open at the seam face. The flat right half closes it.
- **The paths:** polylines in `assembly` with a 4 mm minimum bend radius.
- **Tube width:** the circle round the wires lying side by side, plus the
  clearance, for wire up to 1.6 mm across (26 AWG silicone varies from
  about 1.3 to 1.6 mm).
- **Mouths:** where shared wires enter a side switch's pocket, the plate
  leaves the left half only 1.3 mm deep, so the right half has a 2.5 mm
  recess for them there.
- **Solder room:** 1.5 mm beyond the pins of all three switches.
- **Cut lengths:** each wire's path plus 10 mm, rounded up to 5 mm.

**The wires:**

| Wire | From | To |
| --- | --- | --- |
| trigger | the switch | IO13: the 5V row, pin 4 |
| button A | the front button | IO14: the 5V row, pin 6 |
| button B | the back button | IO15: the 5V row, pin 5 |
| GND chain | GND: the 3V3 row, pin 4 | button A, then button B, then the trigger switch, joined at their terminals with no splice |
| cable 5 V | the cable's red core | 5V: the 5V row, pin 1 |
| cable GND | the cable's black core | GND: the 5V row, pin 2 |

The board is turned antenna-down, so the 5V row is on the gun's right
(−y) and the 3V3 row on its left. The wires cross the bay from the
grooves to the pins.

The side switches' pockets are 2 mm taller and wider than their bodies.
Their wires run over the bodies to the pins: button B's wire passes
through button A's pocket that way. The trigger's two wires come over the
top of its switch's body, inside a pocket that is 1.5 mm taller there, to
its pins. The trigger's own groove runs under button A's pocket, above the
trigger opening.

All these pins are at the camera end, away from the antenna. The cable's
data cores are cut back.

The cable's tube enters at the grip's bottom face, runs up the grip's
middle, forward through the trigger guard and up the chin behind the
board, into the bottom of the bay. Its bends total 195° at a 10 mm radius,
2.5 times the jacket. An earlier S-bend in the grip at a 4 mm radius was
too tight for a real cable. Two 9 × 8 × 6 mm wells round it in the grip,
in the left half, take hot glue: the press fit alone does not grip a cable
under 3.9 mm. The glue goes in before the dry test, and since the closed
half traps it, it holds even if it softens. The frame has no
room left for it beside the side switches.

On its way up the chin it stays 12.5 mm from the antenna. It is a press
fit on the cable's jacket.

### Checks, in tests and at build time
These are the spec's requirements, run on the built meshes:
- **Print:**
  - bed fit and overhangs for each half in print orientation (the existing
    checks);
  - the halves' interference with each other and every part, plus the
    zero-fastener and part-list check.
- **Fit:**
  - nothing rattles: each enclosed part, moved 1 mm along ±x, ±y and ±z,
    collides with a half;
  - the seam lines up when the halves are closed on their pegs.
- **Movement:**
  - the keycap's and the buttons' travel sweeps clear;
  - every wire's swept solid lies inside its tube.
- **Camera and antenna:**
  - the OV2640's view frustum from `optics`, 14° wider each way, checked out to 60 mm. Only
    the part through the front wall is cut, so an outline that strays into
    the view fails the check rather than being cut away;
  - metal within 10 mm of the antenna box from `vendor.ESP32_ANTENNA`.
- **Hand size:** reach, grip length, girth and the envelope, measured on
  the model.
- **Switches and wires:** each switch without its clips clears both
  halves, with solder room beyond its pins, and a ball as wide as each
  bundle passes its mouth.
- **Assembly order:** each part slides from its open side to its place past
  the parts already fitted, and the right half closes over them all.

`build-small` runs the same checks and fails, naming the part, if any of
them fails.

### Output
`build-small [config.toml] [--out dist]` reads only `[printer]` from the
file. It writes:
- `parts/small-left.stl` and `small-right.stl`, each with a 3MF;
- `bom.md` and `bom.csv`, with the print settings (PETG recommended, 4
  perimeters, 25% infill), what to buy, the wiring table and the assembly
  order;
- `exploded.svg`, with the halves drawn apart along y and the parts
  between them.

`build --all` calls the same builder into `<out>/small-esp32-cam/`, so CI
needs no new step.

### Assembly order
The steps are in `small/output.py` (`ASSEMBLY_ORDER`), written into the
parts list; the README gives the same words, and a test compares them. In
short:
1. Coupon, print.
2. Flash the board, set up its Wi-Fi, check the stream.
3. Push the bare side switches in from outside.
4. Solder the header, the cable and the trigger switch on the bench.
5. Lay everything into the left half.
6. Solder the side switches in place.
7. Check all three buttons with a multimeter: the firmware ignores the
   spare ones, so nothing else would show a bad joint.
8. Close dry; check the stream, the trigger and the 5-second hold that
   opens setup. It proves something only because Wi-Fi was set in step 2:
   a board without it opens setup anyway.
9. Glue.

## Risks / Trade-offs

- **Heat:** the board is sealed in a small body, and a streaming
  ESP32-CAM uses about 1 W.
  → PETG is recommended. A hardware check streams for 30 minutes and
  measures the shell. If it runs too hot, add vent slots: they are holes,
  not parts.
- **Brownouts:** a long, thin USB cable can let the ESP32-CAM reset when
  Wi-Fi transmits.
  → The parts list asks for a cable with 24 AWG or heavier power cores, no
  longer than 2 m, and a decent power bank. A 470-1000 uF capacitor sits
  across the board's 5V and GND pins (the user's call, 2026-12-25). It lies
  crosswise in a pocket behind the wiring bay, across the seam, where its
  own legs reach both pins; the three-wire groove dips under it. A lip
  narrower than the can stops it from following its legs into the bay.
- **Not repairable once glued.**
  → The dry test comes before the glue. A new pair of halves is about 90 g
  and 3 hours of printing, and the bought parts survive only if you cut
  the halves apart.
- **Estimated board dimensions:** the camera's and parts' positions on the
  ESP32-CAM are estimates (task 2.2 of `rework-case-bones-and-modules`).
  → The pockets and lens hole follow the `vendor` numbers, so measuring
  one board and correcting `vendor` fixes both guns.
- **Weaker Wi-Fi:** the antenna points down into the chin, close to the
  child's fingers.
  → Play distance is a few metres to the screen. This matches the user's
  earlier choice of antenna down.
- **IO15 is a boot strap and today's firmware refuses it as a button pin.**
  → A button to GND is harmless at boot: pressed, it only silences the
  ROM log. The follow-up firmware change must accept IO15, and give both
  buttons actions.
- **A cable on a child's toy.**
  → The README asks for adult supervision and a cable no longer than
  needed.
- **Keycap profiles differ in height,** which moves the reach and how far
  the side keycaps stand out.
  → The side switches lie at the seam, as deep as they go, and the layout
  uses a cap measured by hand, its top 17.43 mm above the plate. One of
  14.6 mm fits too: it sits 0.6 mm below the side, and the reach is 2.8 mm shorter, still in the 42–50 mm window. One of 18.4 mm leaves the finger its 17 mm. The parts list gives the range.

## Migration Plan

This is new and additive, so nothing migrates. To roll back, remove the
`small` package, the CLI command and the `build --all` hook.
