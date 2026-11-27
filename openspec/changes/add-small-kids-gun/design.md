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
  box, the OV2640 with its view angles, the MX switch with its 14 mm
  cut-out and 4 mm travel, and the 6×6 tactile switches;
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
- `bom`: the parts list, wiring table and assembly order.

The modular `Assembly`, `Config`, `bom` and `catalog` are built around
bones, kits, drawers and bolts. Bending them to cover a two-part gun would
add a branch to every function. A sibling package that reuses only the
geometry, checks and vendor layers keeps both designs simple.

*Alternative:* a `model = "small"` key in `Config`. This was rejected because
almost every existing key (power, mechanism, barrels, style, feedback)
would mean nothing for it.

### Layout (x forward, y left, z up, in mm; seam on y = 0)

**Overall:** about 110–128 long and 90–105 tall, depending on the look, and
33 wide everywhere. Each half lies flat on its side to print, so the gun
is one thickness throughout, and the 27 mm board sets it.

**Nose:**
- The ESP32-CAM stands upright with its camera face forward. It is turned
  so the SD and camera end is at the top and the antenna at the bottom, as
  in the modular nose.
- The board's back is at x 0 and its top 3.5 mm under the top face. It
  spans the seam, 13.5 mm into each half.
- Because the board is 40.5 mm tall, the nose comes down below the frame
  as a chin in front of the trigger.
- The lens looks out through a hole in the front wall. Half the hole is in
  each half, so each half prints a notch that opens upward.

**Wiring bay:** behind the board, x −14 to 0. It holds the header pins
(2.5 mm of plastic and 6 mm of pin) and the solder joints at the pin tips.

**Frame:** behind the bay, about 26 tall, out to the grip's back at about
x −75.

**Grip:**
- Hangs about 15° back from the frame. It is 21 mm deep by 33 mm wide,
  with 5 mm 45° chamfers on its four long edges: a girth of 99.5 mm
  measured on the model, and a length of 67.7 mm.
- The other edges have 3 mm chamfers. The trigger guard's bar is at least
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
- Two `tact-13` switches (6×6 mm with a 13 mm stem) on the left face of
  the frame, at x −60 and −50 and z −13: about 18 and 28 mm forward of the
  grip's back and 13 mm above the grip.
- A 5 mm stem can't reach out through the 16.5 mm half and stand 1 mm
  proud. The 13 mm stem can, and it leaves an 8 mm wall round it.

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
One filament change at 0.8 mm shows the second colour in the lines and
the chamfers.

**The chosen look is Drifter, softened:** a wild west revolver with alien
details. Its 1:1 sketch, with the outline paths in mm, is `sketches/drifter.html`
in this change.
- **The wild west parts:**
  - a fluted cylinder over the board;
  - a front sight;
  - a lug under the camera;
  - a claw hammer;
  - a rounded heel on the grip.
- **The alien details:**
  - low vertebra bumps along the top;
  - veins through the grip;
  - two oval eyes.
- **How it prints:** wood-fill filament for the faces, then one change at
  0.8 mm to glow-in-the-dark filament, which shows in the lines, the eyes
  and the chamfers.
- **Softened for small hands:**
  - no tip or corner on the outline is rounded less than 4 mm;
  - the vertebrae are smooth, with no notch between them;
  - the chamfers are 3 mm, and 5 mm on the grip's long edges.
- **Size:** 126.5 long by 103.8 tall, with a reach of 45.6 mm.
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
chamfer. Two wedge cuts then take the grip's straight front and back
edges to 5 mm.

### Printed on the outer side, seam up
Each half lies on its flat outer side. Its pockets, grooves and peg holes
all open upward from the seam face, so nothing has a roof. Holes through
the outer side, for the button stems, are vertical in print. Each edge
on the bed has a 45° chamfer.

*Alternative:* printing on the seam face, so the outside is the top surface.
This was rejected because every pocket would then be a roof over air.

The cost is flat sides, which suit a toy blaster.

### Joined by glue; pegs only line the halves up
- **Glue:** gel CA or 2-part epoxy, on the seam faces only. Glue stays at
  least 2 mm from any pocket.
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

**The tactile buttons:**
- Each sits in a pocket in the left half, against the outer wall, with its
  stem through that wall.
- A boss on the right half rises across the seam and backs the switch's
  body, so a press bears on printed plastic and not on the solder joints.

All these fits come from `Printer.clearance`.

### Wires laid in grooves, closed into tubes by the other half
- **The grooves:** each wire, or bundle, has a U-groove wholly in the left
  half, open at the seam face. The flat right half closes it.
- **The paths:** polylines in `assembly` with a 4 mm minimum bend radius.
- **Tube width:** the bundle's diameter plus the clearance. The wires are
  26 AWG silicone (1.4 mm), and a bundle is sized as √n wires.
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

Button B's wire passes through button A's pocket, over the boss behind
it. The trigger's two wires come over the top of the switch's body,
inside a pocket that is 1.5 mm taller there, to its pins.

All these pins are at the camera end, away from the antenna. The cable's
data cores are cut back.

The cable's tube enters at the grip's bottom face. It makes two 90° turns
inside the grip, rises up the grip's middle behind the switch, and runs
along the top of the frame over the buttons to the bay. It is a press fit
on the cable's jacket.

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
  - the OV2640's view frustum from `optics`, checked out to 60 mm. Only
    the part through the front wall is cut, so an outline that strays into
    the view fails the check rather than being cut away;
  - metal within 10 mm of the antenna box from `vendor.ESP32_ANTENNA`.
- **Hand size:** reach, grip length, girth and the envelope, measured on
  the model.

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

### Assembly order (written into the parts list)
1. Flash the ESP32-CAM through its header with the USB-serial programmer.
2. Cut the wires and solder them: the GND chain through the switches,
   then the board's pins, then the cable.
3. Lay everything into the left half.
4. Close the halves dry on the pegs, power up, and check the stream, the
   trigger and setup mode (holding the trigger at boot).
5. Open the halves, glue the seam faces, close them, and tape or clamp
   until the glue cures.

## Risks / Trade-offs

- **Heat:** the board is sealed in a small body, and a streaming
  ESP32-CAM uses about 1 W.
  → PETG is recommended. A hardware check streams for 30 minutes and
  measures the shell. If it runs too hot, add vent slots: they are holes,
  not parts.
- **Brownouts:** a long, thin USB cable can let the ESP32-CAM reset when
  Wi-Fi transmits.
  → The parts list asks for a cable with 24 AWG or heavier power cores, no
  longer than 2 m, and a decent power bank. If brownouts still happen, a
  capacitor would be a follow-up and an extra part, so that's the user's
  call.
- **Not repairable once glued.**
  → The dry test comes before the glue. A new pair of halves is about 50 g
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
- **Keycap profiles differ in height,** which moves the reach by about
  2 mm.
  → The layout uses a typical Cherry-profile height. The 42–50 mm window
  covers OEM, Cherry and DSA keycaps.

## Migration Plan

This is new and additive, so nothing migrates. To roll back, remove the
`small` package, the CLI command and the `build --all` hook.
