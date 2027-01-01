# The Boresight gun case

A printable, modular case for the two self-contained guns: the ESP32-CAM
(Wi-Fi to the server) and the Raspberry Pi Zero 2 W (a USB mouse, or a
console on a TV, on its own). One set of bones takes either board, one,
two or no barrels, any of four power drawers, either trigger mechanism and
switch, a feedback device, and Start and Select buttons. Two cover styles
change how it looks, and a published interface lets you design your own.

**Only [the small gun](#the-small-gun) can be built today. Do not print or
wire the modular gun yet:** see [What can be built today](#what-can-be-built-today).

**Never yet printed.** Every part is checked by a computer for bed fit,
support-free printing, interference with its neighbours and with every
purchased part, the bolts' clearance from everything that works, the
antennas, the camera's view and the cover keep-outs (`uv run pytest`
here). Nothing has been printed or assembled. Every dimension of a
purchased part is from a datasheet or a typical listing until measured
(see `src/boresight_case/vendor.py`, which says which), and the checklist
at the end lists what only a printed gun can confirm.

    cd hardware/case
    uv sync
    uv run boresight-case build my-gun.toml --out dist    # one configuration
    uv run boresight-case build --all --out dist          # every shipped one
    uv run boresight-case coupon --out dist               # the fit coupon first
    uv run boresight-case build-small --out dist          # the small gun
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

## Modules

The case is three layers. **Bones** carry only connections. **Modules**
are everything that works, each in one bone. **Covers** give the look and
hold nothing up.

Every end of the receiver and of a barrel is the same **port**: a 31 x 45
mm opening, 12 mm deep, keyed by a rib under its top wall. Whatever fills
it carries the standard tenon: a barrel, the rear cap, the Pi's camera
module or the ESP32-CAM's nose. A remixed barrel fits as long as it carries
that tenon. Inside the receiver and the barrels, **rails** on both walls
take 2 mm carrier plates, between the port zones at each end.

| Module | Part | What it is |
| --- | --- | --- |
| Receiver | `receiver` | A bone. Ports at both ends, rails on both walls, the grip's socket underneath, and in its left wall the switch's slot, the LEDs' windows and the buttons' holes |
| Barrel | `barrel` | A bone, the same part for each barrel. Its tenon goes in the port behind it; its muzzle is a port. Rails, the window in its floor and the vent in its right wall |
| Grip | `grip` | A bone. The drawer's bay, the trigger's pocket at the top of its front, a boss down its back for the backstrap bolt and one at the bottom of its front for the drawer's thumbscrew |
| Rear cap | `rear-cap` | A bone: a plate and the tenon |
| Hub | `hub` | On the receiver's left rails above the grip: the regulator, the ideal diode, the power switch, the power and status LEDs, a socket for every lead and the 5 V and GND test pins |
| Trigger | `trigger-housing-*`, `trigger-blade`, `button-plunger`, `switch-plate-*` | In the grip's pocket, held by one bolt. A blade on an M3 pivot bolt, or a push button; either switch on a swappable plate |
| Power drawer | `drawer-aa`, `drawer-aaa`, `drawer-18650`, `drawer-usb` | Cells, the 18650's charger, or the USB tether's cable, locked by a thumbscrew |
| Feedback | `feedback-vibration`, `feedback-solenoid`, `solenoid-strap`, `feedback-lra` | One optional carrier on the receiver's right rails |
| Buttons | `button-panel` | Start and Select, on the left rails ahead of the hub (Pi only) |
| Spacers | `spacer-*` | Fill the rest of each run, so every carrier is held lengthwise |
| ESP32-CAM kit | `nose-esp32-cam`, `nose-sleeve` | The nose, in the muzzle port, holding the board 24 mm ahead of it |
| Pi kit | `camera-pi`, `sled-pi-zero-2w`, `pi-retainer`, `cable-clamp` | The camera module in the muzzle port, the Pi on its sled in the last barrel, the posts that hold it there, and the cables' clamp |
| Covers | `skin-*`, `accent-*` | Halves for the receiver, each barrel and the grip, and a ring at the muzzle |
| Spacer collars | `spacer-collar` | Stand in for the covers' flanges on a bench build |

No module spans a joint, so each bone comes off with its own modules
inside, and the gun aims and fires with no covers at all.

### Steel only

Every joint, module and cover is held by steel through the plastic. No
printed hook, slide rail, snap or flexing latch holds a part, so a printed
feature never carries the load that keeps a part on the gun.

- **Port bolts.** Each port takes two M3 x 50 bolts across the gun, 6 mm in
  from its mouth, at z = +12 and -12. Each passes the left cover, both bone
  walls, the crush tube of whatever fills the port and the right cover, and
  takes a nylon-insert lock nut in a hex pocket in the right cover, on a
  washer under its head. The crush tube takes the clamp, so the bolt
  squeezes a solid stack, not a hollow box. Tighten each hand-tight plus a
  quarter turn.
- **The grip** is held by the grip bolt across its tenon, and its covers by
  the backstrap bolt through the boss down its back. Neither crosses the
  drawer's bay.
- **The trigger** is held by one M3 x 12 up through its housing's top plate
  into a nut on the receiver floor's inside.
- **The drawer** is locked by a captive M3 thumbscrew through its foot,
  into a nut in the grip's front boss. It turns by hand.

A standard gun has 9 bolts: two at each of three ports, the grip bolt, the
backstrap bolt, and the trigger's. A long gun has 11, a compact gun 7.
A full teardown needs only the 2.5 mm hex key. Every nut sits in a hex
pocket in the covers, so no wrench is needed, and no bolt threads into plastic. Inside a
module, boards are held by M2.5 screws into nuts in printed bosses; a
teardown leaves them alone.

**Building without covers.** Fit a `spacer-collar` on each side of each
through-bolt where a cover's flange would be: the same bolts then hold the
bones. The nuts then have no pocket: hold each with a 5.5 mm wrench.

`fastener = "insert"` in `[printer]` puts a hole for a 4.6 mm M3 heat-set
insert where the trigger bolt's nut was. The through-bolts always take lock
nuts.

## Building the modular gun

These are the steps for the standard gun: an ESP32-CAM, one barrel, the
blade with an MX switch, AA cells and no feedback. Every configuration's
parts list (`bom.md`) gives its own, with the hub's connections. They are
the best order the parts allow today, and **they do not lead to a working
gun yet**: `boresight-case check my-gun.toml` lists the step where each
known fault stops you.

1. Print the fit coupon and set the clearance from it, then print the
   parts.
2. Trigger, 1. Solder the trigger lead to the switch's two pins. Put the
   switch loose into the blade's housing from below, held back, slide the
   empty switch plate into its slot from the top, and press the switch
   forward into the plate until it clicks.
3. Trigger, 2. Press a plain M3 nut into the housing's right boss. Work the
   blade in from below with the spring on its spigot, and drive the pivot
   bolt (M3 x 12) in from the left. Drop the lock nut into its slot in the
   front block and turn the stop screw (M3 x 12) into it from below.
4. Hub, 1. Cut the perfboard to 40 x 32 mm and solder the hub's parts to
   it, following the hub's connections in the parts list.
5. Hub, 2. Press a plain M3 nut into the receiver's floor, over the trigger
   bolt's hole. Drop the two M2.5 nuts into the hub plate's bosses and
   slide the bare plate into the receiver's left rails from the rear. Bring
   the board in from the rear, 7 to 8 mm further in than its place, push it
   onto the plate, and fit its two M2.5 screws.
6. Slide the left-hand spacer into the left rails from the front.
7. Nose, 1. Put no memory card in the ESP32-CAM. Stick the 1 mm foam on
   its card slot and fold the camera flat over it. Hold the board
   lengthwise, its camera end first and the lens toward the gun's right
   side, and push it into the nose from behind. Once the camera end is
   past the narrow part, turn the board upright, the lens forward and
   the antenna down, and press it between its guides against its stops.
   It goes in before the debug board, or not at all.
8. Nose, 2. Solder the socket, the BOOT button and the debug lead to the
   debug board, and the capacitor under it. Fit the board under the nose's
   top with its M2.5 screw. Push the debug plug onto header row -1, pins 3
   to 8, and the board lead's plug onto row +1, pins 1 to 6. Push the light
   guide into its hole from outside.
9. Nose, 3. Slide the sleeve in from behind, over both plugs, the board
   lead through its middle. Slide the muzzle ring onto the nose from
   behind.
10. Grip, 1. Solder the battery lead to the two spring contacts and fit
   them under the bay's ceiling. Drop a plain M3 nut into the slot at the
   bottom of the grip's front. Put the trigger into its pocket from the
   front.
11. Grip, 2. Hold the grip about 20 mm under the receiver and plug the
   battery lead and the trigger lead into the hub from below. Push the grip
   home, and drive the trigger bolt (M3 x 12) in from below, behind the
   trigger, into the nut on the receiver's floor.
12. Push the barrel into the port ahead of it.
13. Lead the board lead back through the gun to the receiver, push the nose
   into the last port, and push the lead's plug into the hub's esp32-cam
   socket through the receiver's right-hand window.
14. Slide the right-hand spacers into the right rails from the rear, and
   push the rear cap into the rear port. They go in last: they close the
   way to the hub.
15. Fit the covers from the sides, a lock nut in each hex pocket of the
   right-hand ones, and drive the through-bolts (M3 x 50, each on a washer)
   in from the left.
16. Drawer. Fit the 4 x AA holder and the two flat contacts, and solder
   them together. Put the O-ring and the thumbscrew in the drawer's foot,
   push the drawer into the grip and turn the thumbscrew in by hand.

With the push button in place of the blade, steps 2 and 3 are:

2. Trigger, 1. Solder the trigger lead to the switch's two pins. Put the
   switch loose into the button's housing from below, held forward, slide
   the empty switch plate into its slot from the top, and press the switch
   back into the plate until it clicks.
3. Trigger, 2. Press a plain M3 nut into the housing's right boss. Put the
   button in from below with the spring on its spigot, and drive the guide
   bolt (M3 x 12) in from the left, under the button's tongue. Drop the
   lock nut into its slot and turn the stop screw (M3 x 12) into it from
   the front, through the hole in the button's pad.

## The trigger

The trigger module sits in a pocket at the top of the grip's front, its
top plate against the receiver's underside, and is held by the trigger
bolt. It comes in two mechanisms in the same housing outline, both taking
the same two switch plates. Pick one with `mechanism` in `[build]`:

| `mechanism` | Parts | How it moves |
| --- | --- | --- |
| `bolt` (default) | `trigger-housing-bolt`, `trigger-blade` | A blade on an M3 x 12, the pivot bolt. Pulled back toward the palm, its tail, above the pivot, swings forward onto the switch |
| `button` | `trigger-housing-button`, `button-plunger` | No lever: a push button pressed straight back, its head on the switch, moving exactly as far as the switch does |

From the grip's back to the blade's face is about 68 mm at the finger.

### Building the trigger

The steps are in [Building the modular gun](#building-the-modular-gun). Both
mechanisms take a return spring (a ballpoint pen's usually fits) on the
spigot behind the moving part, and a stop screw in a nylon lock nut. The
blade turns on the pivot bolt; the button runs over the guide bolt. The
plate goes into its slot empty and the trigger switch is pressed into it
afterwards: with the switch in it, the plate does not pass the slot. The
microswitch's plate fits neither the slot nor its switch yet.

**Changing the switch.** Undo the trigger bolt, lower the housing, and take
out the moving part and spring. Press the switch out of its plate, lift the
empty plate out, and fit the other the same way it was built.

**Changing the mechanism.** Undo the trigger bolt and swap the whole
housing; move the switch plate, switch and spring across. The trigger lead
stays as it is.

**Setting the stop.** The stop screw decides where the pull ends: past the
switch's actuation, before its end of travel. As built, an MX switch stops
at 3.0 mm of its 4.0 mm (actuates at 2.0); a lever microswitch at 2.0 mm
(operates at 1.6, bottoms at 2.4). On the blade, an arm from it reaches
forward under the switch, and its tip drops onto the stop screw's tip:
with the trigger pulled fully, turn the screw up until the switch clicks
with a little travel to spare. On the button, the plunger's pad meets the
stop screw's head: reach it with the hex key through the hole in the pad.
The lock nut's nylon ring holds the screw wherever you leave it.

## The board kits

### ESP32-CAM

The board rides in the nose, 24 mm ahead of the muzzle port, camera
forward and **antenna down**. As the datasheet shows it, the camera folds
over the micro-SD slot at the board's 5V/3V3 end, which is up, about 10 mm
above the bore; the ESP32-S module and its PCB antenna are on the board's
back, at the other end. The nose's tenon fills the muzzle port; a retainer
sleeve inside the tenon, crossed by the port's two bolts, presses the
board against stops in front. Nothing metal comes within 10 mm of its
antenna: the nearest bolt is about 30 mm away. The camera's opening fits
the lens the board is sold with (66 degrees), not a wide-angle one.

| Connection | Pin | Notes |
| --- | --- | --- |
| Trigger | GPIO13 and GND | Through the hub; the board's plug is a Dupont 1x6 on header row +1, pins 1-6 |
| Power | 5V and GND | From the hub's regulator, on the same plug; the 470-1000 uF capacitor sits under the debug board, but no wire brings it 5V yet |
| Feedback | GPIO12, or GPIO14 (SDA) and GPIO15 (SCL) | On the same plug |
| Status LED | GPIO33 (on the board) | A 20 mm piece of clear 1.75 mm filament, the light guide, its lower end cut at 45 degrees and the cut turned to the board, carries its glow up through a window in the nose's top |

These are the firmware's defaults (`firmware/boresight-cam`): no setting
needs changing.

**Flashing and reading the log in place.** A second plug on header row -1,
pins 3-8 (IO0, GND, VCC, U0R, U0T, GND), goes to the debug board under the
nose's top. Its 6-pin socket opens on the nose's top in the common FTDI
order: GND, nc, nc, RX (U0R), TX (U0T), nc. A 3.3 V USB-serial adapter
plugs straight in. VCC is left unconnected: it is an output, and the gun
powers the board. So is pin 8, the one beside U0T: many boards print GND
there, but on some it is the reset. To flash, hold the BOOT button (IO0 to
GND), beside the socket, while switching the gun on, then flash through
the socket. To read the log, just plug in.

### Raspberry Pi Zero 2 W

A Camera Module 2 or 3 sits on four pegs on the camera module in the
muzzle port, its ribbon's connector down. The muzzle's upper bolt runs
through the posts of the upper two; both use the same module. The Pi rides
on its sled on the last barrel's left rails, right behind it, ports facing
down onto the window in the barrel's floor, joined to the camera by a 38
mm Pi Zero camera ribbon. The sled's front lug holds the camera board on
its standoffs, and the retainer's four posts, from the right rails, hold
the Pi on its pegs. A 14 x 14 x 6 mm heatsink on the processor faces the
vent in the barrel's right wall.

| Connection | Header pin | Notes |
| --- | --- | --- |
| Trigger | GPIO17 (pin 11) and GND (pin 9) | Through the hub, on the Pi signal lead: one Dupont 1x10 on the odd pins 1-19 |
| Status LED | GPIO27 (pin 13) | The hub's status LED, beside the power switch, through the left cover |
| Start and Select | GPIO4 (pin 7) and GPIO10 (pin 19) | The optional buttons. Today's software has no setting for them and refuses `start` or `select` in `[pins]`: they do nothing yet |
| Feedback | GPIO22 (pin 15), or I2C1 (pins 3 and 5) | The vibration motor or solenoid's drive, or the LRA's driver |
| Power | The PWR port | A right-angle micro-USB plug, on its lead from the hub |

These are the defaults in `deploy/pi/boresight-gun.example.toml`.

**Cables at the window.** HDMI (a right-angle mini-HDMI plug) and USB go
straight up into the Pi through the window, with every cover fitted; no
cable runs through the gun. A clamp bar under the barrel, on a hand-turned
thumbscrew, takes any pull on them. On batteries, the Pi runs from the hub
like any board. On a USB host cable, fit the tether drawer without its
cable and plug the host into the Pi's USB port at the window: the hub's
5 V then comes from the Pi, and the ideal diode keeps it out of the
regulator. Do not do this with a battery drawer switched on: the cells
would feed the host.

**The micro-SD card.** Take the barrel off: the card comes out of the
sled's rear end.

## Power

Every drawer feeds the hub:

    cells in the drawer -> its flat contacts -> the battery lead's spring
    contacts in the grip -> the hub's power switch -> the regulator ->
    the ideal diode -> 5 V to the board and the feedback device

One 1.5 A buck-boost regulator on the hub makes 5.1 V from anything
between about 2.7 and 6.5 V, so every drawer feeds the same path, for
either board. The solenoid alone takes its pulses from the cells after the
switch, through a fuse, not through the regulator. The power switch comes
out of the receiver's left side above the grip, where a safety would be,
with the power LED beside it.

| Drawer | For | Holds |
| --- | --- | --- |
| `aa` | ESP32-CAM or Pi | A 2 x 2 AA holder (alkaline or NiMH) |
| `aaa` | ESP32-CAM or Pi | A 2 x 2 AAA holder |
| `18650` | ESP32-CAM or Pi | A 1 x 18650 holder and a USB-C TP4056 charger with protection |
| `usb` | ESP32-CAM or Pi | The tether's cable, weaving between three posts; for a Pi on a host cable, fit it without the cable |

**Changing cells.** Undo the thumbscrew under the grip by hand and pull the
drawer out. Change the cells, push it home and tighten the thumbscrew. Its
contacts meet the springs as it goes home: no tool, no wire to unplug. It
only goes in one way round.

**Charging the 18650.** Turn the switch off and plug a USB-C charger into
the port in the drawer's base. The charger's LEDs show through a window in
the grip's front.

**Cell safety.** Use a protected 18650 (a button-top cell up to 70 mm), or
rely on the charger's DW01 protection. Mind the polarity marks in the
holders. NiMH cells in series should not be run flat.

## The hub and its leads

Every module meets the hub by one lead with a JST-XH plug at the hub's end,
so any one of them can be unplugged and tested on its own. The battery and
trigger leads plug in from below, out of the grip's bore. The 5 V and GND
test pins point to the middle of the receiver: reach them through its
right-hand window before the right-hand spacer or a feedback carrier goes
in. Each lead's length is the
build's (the bill of materials lists each for its configuration); the
battery, trigger and feedback leads are at most 60 mm.

| Lead | From | At the hub | Ways |
| --- | --- | --- | --- |
| battery lead | the grip's spring contacts | JST-XH 2 | + and - from the cells |
| trigger lead | the switch | JST-XH 2 | the switch and GND |
| feedback lead | the feedback carrier | JST-XH 4 | see Feedback |
| buttons lead | the button panel | JST-XH 3 | GPIO4 (Start, pin 7), GPIO10 (Select, pin 19), GND |
| board lead | the ESP32-CAM, header row +1 pins 1-6 | JST-XH 6 | 5V, GND, IO12, IO13, IO15, IO14 |
| debug lead | the ESP32-CAM, header row -1 pins 3-8 | (the debug board) | IO0 to BOOT, GND, VCC not connected, U0R to RX, U0T to TX, pin 8 not connected |
| Pi signal lead | the Pi's header, odd pins 1-19 | JST-XH 10 | pin 1 3V3, 3 SDA, 5 SCL, 7 GPIO4, 9 GND, 11 GPIO17, 13 GPIO27, 15 GPIO22, 17 3V3, 19 GPIO10 |
| Pi power lead | the Pi's PWR port | JST-XH 2 | 5V and GND |

GPIO4 and GPIO10 are free unless 1-Wire or SPI is enabled on the Pi.

## Feedback

One optional carrier on the receiver's right rails, next to the hub. All
three fit the same place; changing the device changes only the carrier and
its lead. Without one, `spacer-40` takes its place. Each driver's input has
a 10 k pull-down, so a device never runs at power-up or with today's
software, and GPIO12 (one of the ESP32-CAM's boot-strapping pins) stays low
at boot. Nothing drives them yet.

| `feedback` | Device | Driver | Pins |
| --- | --- | --- | --- |
| `vibration` | A 10 mm coin motor, from the hub's 5 V | A transistor driver, its board holding the motor in its ring | Pi GPIO22 (pin 15); ESP32-CAM GPIO12 |
| `solenoid` | A 5 V push-pull solenoid, from the cells after the switch, kicking into an anvil on its own carrier | A MOSFET module with a flyback diode | Pi GPIO22 (pin 15); ESP32-CAM GPIO12 |
| `lra` | A 10 mm coin LRA | A DRV2605L at I2C address 0x5A, from the board's 3.3 V (no wire brings the ESP32-CAM's yet) | Pi I2C1, pins 3 and 5; ESP32-CAM GPIO14 (SDA) and GPIO15 (SCL) |

The solenoid is refused on the USB tether, which has no cells. To bench
check a motor or solenoid carrier, unplug the board's lead from the hub
first, then touch the carrier's drive line to the hub's 5 V test pin: it
runs while touched and stops when released. With the board's lead plugged
in, that would put 5 V on its 3.3 V pin.

## Skins

The look is a set of covers over the bones: a left and a right half for the
receiver, for each barrel and for the grip, and a ring at the muzzle. Every
cover section ends on a line of port bolts, so each port's bolts clamp the
covers either side of it; the grip's covers come up the receiver's flank to
meet the receiver's at the grip bolt. Changing style means changing covers
only; nothing inside moves, so the gun keeps its zero. Accent parts print
separately, in a second colour, and are trapped between a cover and the
bone: no glue.

| Style | Parameter | Default | Range | What it does |
| --- | --- | --- | --- | --- |
| `minimal` | `shroud_length` | 0 | 0 to 20 | How far the muzzle ring reaches past the muzzle (mm) |
| `minimal` | `chamfer` | 1.2 | 0.4 to 2 | The 45-degree chamfer on every outer edge (mm) |
| `minimal` | `grip_texture` | `grooves` | `grooves`, `none` | Shallow grooves across the grip's flanks |
| `blaster` | `shroud_length` | 16 | 6 to 30 | The flared muzzle ring's length (mm) |
| `blaster` | `fin_height` | 7 | 0 to 12 | The dorsal fin's height over each barrel (mm); 0 removes it |
| `blaster` | `chamfer` | 2 | 1 to 2.2 | The faceting chamfer (mm) |
| `blaster` | `accents` | true | true, false | A stripe down each side of the receiver, as separate parts |

Set them in `[style]`. A value outside its range is refused, naming the
parameter and the range. Every value inside it builds covers that pass
every check.

### Designing your own skin

Every build writes the skin interface to `interface/`:
`skin-interface.step` (open it in FreeCAD, Fusion, Onshape or any CAD
tool) and `skin-interface.json` (the same, as numbers). Coordinates are the
gun's, in mm: x forward along the camera axis, y to the gun's left, z up.

- **Core envelope.** The solid named `core envelope` is the core's outside.
  A cover may touch its surface, never enter it: no hook, tab or peg holds
  a cover, only the bolts.
- **Bolts.** Every through-bolt is a named solid, with the flange a cover
  must have there: 3 mm, with a 3.4 mm clear hole, on each side. On the
  right, the cover carries a hex pocket for the M3 lock nut, 5.5 mm across
  flats and 2 mm deep from its outer face. They are `rear port bolt upper`,
  `rear port bolt lower`, `receiver port bolt upper`,
  `receiver port bolt lower`, `barrel 1 port bolt upper`,
  `barrel 1 port bolt lower`, `barrel 2 port bolt upper`,
  `barrel 2 port bolt lower` (a long gun), `grip bolt` and `backstrap bolt`.
- **Keep-out zones.** No cover may enter any of these named solids:
  `view ov2640`, `view cm2`, `view cm3` (each camera's field of view);
  `trigger` (its travel, the finger's room, the stop screw's and the
  trigger bolt's access from below); `switch, LEDs and buttons` (the power
  switch, the LEDs and the Start and Select buttons on the left side);
  `rear cap removal`; `drawer and thumbscrew` (everything under the grip's
  base); `charge indicator` (the 18650 charger's LEDs); `window and plugs`
  (under each barrel: the Pi's plugs, cables and clamp); `vents` (the
  Pi's vent); `nose top` (the ESP32-CAM's debug socket, BOOT button and
  light guide); `camera and nose removal` (their way out forward); and
  `bolt access` (each bolt's head and hex key, and each nut).
- **Antenna zones.** `antenna esp32-cam` and `antenna pi-zero-2w` reach 10
  mm round each board's antenna. A plastic cover may pass through them; a
  metal or metal-filled one may not.
- **Print rules.** Covers print flank down: give each half a flat outer
  flank, no downward face steeper than 45 degrees from vertical, and no
  bridge longer than 10 mm.

Then check your parts, exported as STL or 3MF in the interface's
coordinates (add `--metal` for metal or metal-filled parts):

    uv run boresight-case check-skin my-gun.toml left.stl right.stl

It reports each part as conforming, or every violation with the zone or
bolt it breaks.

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

## The small gun

A second, much simpler gun for a child's hand, separate from the modular
one: the ESP32-CAM in the nose, three Cherry MX switches with 1u keycaps
(the trigger, and two spare buttons on the left side under the thumb) and
a USB cable for power out of the bottom of the grip, with a capacitor
behind the board that carries it through the radio's bursts. No battery,
hub, power switch, plug or screw. It is two halves glued together, in the
Drifter look: a wild west revolver with a fluted cylinder, a front sight,
a claw hammer with the rear sight's notch, and alien veins, the outside
corners of its outline rounded to 4 mm and its grip near an oval. It is
127 mm long, 105 mm tall and 34 mm wide (36 mm with the side keycaps),
with a 45 mm reach to the trigger (60 to 70 mm on the modular gun). The
spare buttons' switches lie deep inside, and their keycaps in wells in the
side, with 0.9 mm of room on every side of a cap 18 mm wide and for its
full 4 mm of travel. Keycaps differ: measure
yours on its switch, from the edge the switch rests on to the cap's top.
At 17.4 mm it stands 2.2 mm out of the side; the lowest, at 14.6 mm, sits
0.6 mm below it and still presses. The tallest it takes is 18.4 mm.

    uv run boresight-case build-small --out dist
    uv run boresight-case build-small my-printer.toml --out dist   # only [printer] is read

This writes `dist/small-esp32-cam/`: `parts/small-left.stl` and
`parts/small-right.stl`, the optional printed caps
`parts/small-trigger-mx.stl` and `parts/small-side-button-mx.stl` (3MF beside
each), `bom.md` and `bom.csv` with the
wiring table, and `exploded.svg`. `build --all` writes it too, so it is in
the CI artifact.

**Print** both halves as exported, with supports off: each lies on its
flat outer side with the seam face up. The pockets and grooves open
upward, and the button wells open onto the bed.

One colour: PETG, which takes the board's warmth better than PLA. For
the Drifter look, use two PLA filaments (never PLA with PETG, they do
not bond): start each half in wood-fill, change to glow-in-the-dark at
0.8 mm and back to wood-fill at 3.0 mm. The cut lines, the eyes and the
chamfered edges then glow, for up to 15 g of glow filament a half. Glow
filament wears out a brass nozzle and wood-fill can clog a 0.4 mm one:
use a hardened nozzle, of the size the wood-fill's maker asks for. Keep
a PLA gun out of hot cars and direct sun.

**Wiring.** The steps below solder every wire. To try things out first,
see "Plugs instead of solder at the board" below. The connections:

- the trigger switch between IO13 and GND: IO13 is the firmware's trigger pin;
- the spare buttons between IO14 and GND and between IO15 and GND;
- the cable's red core to 5V and its black core to the GND beside it;
- the capacitor across those same two pins, its striped side to GND.

One GND wire runs from the GND beside IO0 to button A, on to button B and
on to the trigger switch. The wiring table in `bom.md` gives each wire's ends
and cut length. The wires lie in grooves in the left half, up to three
together, and pass through the switch pockets between them; the right
half closes over them. The cable runs up the grip, through the trigger
guard and up behind the board. Hot glue in two wells in the grip locks it
to the left half, so a pull does not reach the board.

The parts list also names the tools, and the charger and the USB-serial
adapter you need.

**Assemble** in this order:

1. Print the fit coupon (`boresight-case coupon`) and try a switch in
   its 14 mm cut-out. If it is tight, file the cut-out: the clearance
   setting does not change it. The ESP32-CAM should drop through its
   frame, and the camera's square body (8.5 mm) through the hole beside
   it: the gun's pockets are the same size. Measure the cable (at most
   4.5 mm thick) and the capacitor (at most 8 mm across and 15 mm long).
   Then print both halves, and clean off anything that sags in the two
   side wells, whose inner ledges print over air.
2. Flash the ESP32-CAM before anything is soldered to it: "Configure and
   flash" in the project's main README has the wiring. The USB-serial
   adapter needs 3.3 V signals, and 5 V for the board's 5V pin: on an
   adapter's 3.3 V the board browns out. Then take the jumper off IO0
   and press RST: a new board opens its setup network, Boresight-XXXX,
   by itself. Start the server on your PC with `--host 0.0.0.0` and a
   `--token` of your own, join the board's network, and enter your Wi-Fi
   and the token. The board's red LED then stays on, or flashes once a
   second. Three flashes and a pause mean a wrong setting, most often
   the token.
3. Push the two bare side switches into the left half from outside, each
   with its two pins toward the top of the gun, until their clips snap,
   and put their keycaps on. Button A is the one nearer the nose. They
   cannot go in once they are wired.
4. On the bench, first cut the USB cable, keep the end with the plug,
   and strip 40 mm of its jacket. Cut the braid and every core but red
   and black back to the jacket. Hold the bare ends apart, plug it in,
   and check with a multimeter that red is +5 V against black: colours
   can be wrong, so go by the meter. Unplug it. Cut the wires to the
   lengths in the wiring table. Solder the header ends of the trigger,
   button A, button B and GND 1 wires, with GND 1 on the GND beside IO0;
   the cable's red core to 5V and its black core to the GND beside 5V;
   and the trigger switch's two wires (trigger and GND 3). Leave the GND
   beside U0T alone: on some boards it is the reset. Solder on the side
   of each pin, not over its tip. Then solder the capacitor's legs to
   the same two pins as the cable, the leg beside its stripe to GND and
   the other to 5V, each inside a piece of the wire's insulation. The
   wrong way round, it can burst.
5. Put no memory card in the board: it would stick out into the plastic.
   Stick the 1 mm foam on the card slot and fold the camera flat over
   it, the lens forward. Lay the board into the left half with its
   antenna down, evenly; the ring round the lens goes into its hole in
   the nose. Lay in the trigger switch, its pins up, with its keycap,
   then the cable, and each wire in its groove; GND 2 goes between the
   two side switches. Prop the half so that it does not rock on the
   keycaps. The capacitor goes into the round pocket behind the board;
   wrap a thinner one in tape until it does not rattle. Wrap a cable
   thinner than 4 mm in tape where it crosses the two wells in the grip.
   Fill the wells with hot glue, level with the seam: that is what holds
   the cable against a pull. Use a low-temperature glue gun, let the
   glue cool, and trim it flush.
6. Solder the loose ends to the side switches' pins, which stand up out
   of the open half. Button A: its own wire on one pin, GND 1 and GND 2
   on the other. Button B: its own wire on one pin, GND 2 and GND 3 on
   the other. Be quick, and keep the iron off the plastic.
7. With the cable unplugged, put a multimeter's black probe on the GND
   beside 5V. IO13, IO14 and IO15 must each connect to it only while
   their button is pressed. 5V, 3V3, VCC and IO0 must never connect to
   it; the capacitor may make 5V beep for a moment. IO12 must not
   connect to IO13.
8. Close the halves dry on their pegs and plug the cable into a 5 V
   charger that gives at least 1 A, not into a computer. Let it run for
   10 minutes: the server's log must name the gun and not lose it, and
   the trigger must fire. Press each side button three times and open
   `http://localhost:7331/sessions?token=` with your token added, on
   the PC: under `buttons`, `a` and `b` must both say 3. Then unplug
   the gun, hold the trigger, plug it in and keep holding until the
   Boresight-XXXX network appears, about 10 seconds. That is the only
   way back into a sealed gun.
9. Glue the gun only when steps 7 and 8 have passed: it does not open
   again. Open the halves, roughen the seam faces with fine sandpaper
   and wipe them clean. Glue the seam faces only, with 2-part epoxy:
   stay 2 mm from the board and switch pockets, and run a thin line 1 mm
   from the wire and cable grooves. Close them on the pegs and clamp or
   tape them for as long as the glue's packet says. Tape round the grip
   gives small hands a better hold.

**Plugs instead of solder at the board.** For experiments, female Dupont
jumper wires (2.54 mm, one pin each, plugs up to 14.5 mm long) fit on the
six header pins the gun uses, so the board comes out again. The other
ends are still soldered. What changes in the steps:

- **The four button wires** (trigger, button A, button B and GND 1): cut
  the far plug off a jumper. Measure from the front edge of the plug that
  is left, and make each wire 15 mm longer than its cut length in the
  wiring table: it leaves the plug at the back and turns round.
- **Power and the capacitor:** cut two more jumpers 40 mm behind the
  plug. Solder one to the cable's red core and the capacitor's 5V leg
  together, and the other to the black core and the leg beside the
  stripe. Cover both joints with heat-shrink or tape, and lay them in
  the space behind the board, between the two rows of pins.
- **Before power:** check each plug against the wiring table. 5V and GND
  are side by side, and swapped they can destroy the board and burst the
  capacitor. Then do step 7.
- **While testing,** hold the halves with tape or rubber bands and skip
  the glue. Before you glue the gun shut, solder the wires or put a dab
  of hot glue on every plug: one that works loose inside cannot be
  reached.

**The camera** is held by its hole and the foam behind it. The opening
fits the lens the board is sold with (66 degrees); a wide-angle one would
see the nose.

**What holds the board.** Its edges stand in a slot, with small ridges that
squeeze it, and solid stops behind its two upper corners take the pull when
you unplug a wire. Slide it in from the open side, evenly. If it is too
tight, shave the ridges with a knife; if it is loose, a strip of tape along
its edge takes up the play.

**The board's two lights.** Each has a window 3.2 mm across. A drop of hot
glue, or a piece of clear filament glued in, spreads the light and keeps
dirt out.

- **Red, in the ramp behind the front sight:** the state of the gun. The
  table under "Watching a camera that has no screen" in the project's main
  README says what each pattern means.
- **White, low on the left side near the nose:** the bright flash light on
  GPIO4, for experiments. Today's firmware keeps it off, since its light can
  reach the camera. If you use it, make it dim and brief: at full power it
  is too bright to look at and warms the board.

**Good to know:**

- The two side buttons are set on the PC, in the server's settings file
  ("The gun's side buttons" in the project's main README): unset, A is
  a right click and B does nothing. They need firmware 0.2.0 or later,
  which a glued gun can still get: its setup page installs updates over
  Wi-Fi. Either button pressed at power-on is harmless: IO15 held low
  only silences the chip's own boot messages.
- To change the Wi-Fi or the token, open setup as in step 8. If the
  power dips while the trigger is held for 5 seconds, setup opens by
  itself: unplug the gun and plug it in again.
- Once the cable is soldered on, never connect a USB-serial adapter's 5
  V to the board: the two supplies would feed each other.
- The trigger's GND runs through both side buttons' pins, so a bad joint
  there stops the trigger too.
- Once glued, the gun is sealed: a fault, or a damaged cable, means a
  new pair of halves.
- Instead of buying keycaps you can print them: `small-trigger-mx.stl` once,
  a curved trigger, and `small-side-button-mx.stl` twice. They push onto the
  stem of an MX switch. The trigger's tip points down and forward, and the
  side button's long side lies along the gun. Print the stem coupon first and
  set the two stem clearances from it: `clearance` does not change these
  caps. Try each on a loose switch: it must go on by hand, stay on, and come
  back up when pressed.
- The gun is not for children under 3: a keycap can be pulled off and
  swallowed. An older child should use it with an adult nearby, on a
  cable no longer than needed.

## What only a printed gun can confirm

Everything above is checked by computer; none of it has been printed.
Tick these off on a first build, and revise `vendor.py` (with caliper
measurements and their source) and the defaults wherever the gun
disagrees. Each item names the scenario of the specification it confirms.

**Printing**

- [ ] The coupon prints in under 30 minutes, and its best clearance on the
  reference printer is recorded here: ____ mm (*Tuning before the full print*)
- [ ] Every part slices with supports off and no unsupported overhang the
  slicer flags (*Slicing with supports off*)
- [ ] Every exported part loads in the slicer flat on the bed, the way it
  was designed to print (*Loading a part*)
- [ ] Buying exactly the bill of materials for an AA ESP32-CAM gun leaves
  nothing missing and no bolt or nut over (*Shopping for an AA ESP32-CAM gun*)
- [ ] The LRA carrier wires up from the bill of materials alone (*Wiring
  the LRA*)
- [ ] A CI run's artifact for a configuration holds everything to print it
  (*Printing without Python*)

**Bones, bolts and teardown**

- [ ] Dropped from 1.5 m onto a hard floor on its muzzle, its side and its
  grip base, a PLA gun has nothing come off or loosen (*A drop onto a hard
  floor*)
- [ ] The receiver's port bolts hold the barrel and both sections' covers
  (*One bolt does three jobs*)
- [ ] With the drawer out, the grip and its covers stay tight (*Changing
  the drawer leaves the grip tight*)
- [ ] A second barrel goes on with the camera module moved forward and two
  more bolts (*From standard to long*)
- [ ] With no barrel, the nose in the receiver's port, the gun aims and
  fires (*A compact gun*)
- [ ] A bone taken out has nothing bought attached (*A bare bone*)
- [ ] The feedback carrier moves into a barrel's rails and is held there
  (*Moving a carrier*)
- [ ] The barrel comes off with its own modules inside (*Taking the barrel
  off*)
- [ ] A tenon offered upside down hits the key rib first (*Nothing goes in
  upside down*)
- [ ] With no covers, on spacer collars, every part is held and the gun
  aims and fires (*Bench test without skins*)
- [ ] A long gun comes apart and goes back with only the 2.5 mm hex key and
  at most 12 bolts (*A full teardown and rebuild*)
- [ ] Twenty rebuilds, and every joint still tightens fully (*Twenty
  rebuilds*)
- [ ] An hour of the solenoid at one kick a second turns no nut (*An hour
  of feedback*)
- [ ] The trigger module comes out by its bolt and its plug, nothing cut or
  desoldered (*Removing the trigger cassette*)
- [ ] An ESP32-CAM gun on the AA drawer converts to the Pi kit with only
  the kit's parts changed (*Converting an ESP32-CAM gun to a Pi gun*)

**Board kits**

- [ ] The ESP32-CAM reflashes with the nose off, every header pin
  reachable (*Flashing without unsoldering*)
- [ ] A USB-serial adapter on the nose's socket reads the log of a running
  gun (*Reading the log*)
- [ ] Holding BOOT while switching on, the board flashes through the socket
  and runs the new firmware after a power cycle (*Flashing in place*)
- [ ] Both Camera Modules sit on the same standoffs, facing forward
  (*Either camera module fits*)
- [ ] The micro-SD card comes out with only the barrel off (*Swapping the
  SD card*)
- [ ] A mini-HDMI cable goes straight into the Pi at the window, covers on
  (*Plugging into a TV*)
- [ ] A hard pull on the HDMI cable leaves its plug seated, the clamp
  holding (*A tug on the cable*)
- [ ] A Pi on the 18650 drawer boots and runs from the cell (*A Pi on the
  18650 drawer*)
- [ ] A Pi on a host cable, the tether drawer fitted without its cable,
  runs as a USB gun, the hub's LEDs and the trigger working (*A Pi on a host
  cable*)
- [ ] After 30 minutes of aiming, the Pi's processor is within 10 C of the
  same board in open air: in case ____ C, open air ____ C, heatsink ____
  (*Temperature after a long session*)
- [ ] A frame captured through the muzzle shows no part of the case in any
  corner, for each camera (*No vignetting*)
- [ ] The trigger and status LED work on the default settings, on both
  kits (*No software change*)
- [ ] The status LED is visible while aiming (*Checking the solve state
  while aiming*)
- [ ] With the buttons and console mode configured, Start reaches the game
  and the trigger still works (*Starting a game*)
- [ ] The ESP32-CAM's Wi-Fi range inside the case is enough at the
  distance you play from: ____ m

**Power**

- [ ] The 18650 drawer replaces the AA drawer, locked by its thumbscrew,
  nothing else changed (*Changing battery type*)
- [ ] A drawer offered the wrong way round does not enter far enough to
  touch the contacts (*A reversed drawer does not go in*)
- [ ] AA cells change by hand, no tool or unplugging (*Swapping AA cells*)
- [ ] The hub's test pins read 4.75-5.25 V with only the left receiver
  cover off (*Testing the supply*)
- [ ] Any one plug pulled from the hub leaves the rest working (*Taking one
  module out of the circuit*)
- [ ] Four NiMH cells at 1.0 V each keep a streaming ESP32-CAM within 4.75
  to 5.25 V (*Nearly flat NiMH cells*)
- [ ] And a Pi aiming with HDMI and the motor running: ____ V (*The Pi at
  full load*)
- [ ] With the switch off, the gun draws nothing from the cells
  (*Switching off*)
- [ ] The 18650 charges through the drawer's base with the switch off, its
  LED visible (*Charging overnight*)
- [ ] Run down, the 18650 is cut off by its protection (*Running the cell
  down*)

**Trigger**

- [ ] Pulled with the index finger, the blade moves back toward the palm
  and the switch actuates (*Pulling with the index finger*)
- [ ] An MX-style switch snaps into its plate and the trigger actuates it
  (*Fitting an MX-style switch*)
- [ ] The microswitch plate swaps in with the mechanism and lead unchanged
  (*Changing to a microswitch*)
- [ ] A hard pull or press ends on the stop screw, past actuation, with
  either plate and both mechanisms (*A hard pull*)
- [ ] The trigger returns and releases on every pull (*Release with a light
  microswitch*)
- [ ] The button, with the MX plate, actuates the switch and moves as far
  as it does (*A button instead of a lever*)
- [ ] A 50 N pull at the blade moves nothing in the pocket: ____

**Feedback**

- [ ] The vibration carrier swaps for the solenoid's, the lead into the
  same socket (*Changing the vibration motor for the solenoid*)
- [ ] A carrier slid in with its spacers cannot move once the barrel is
  bolted back (*Fitting a carrier*)
- [ ] The solenoid pulsing on four NiMH cells keeps the Pi running within
  4.75-5.25 V (*A kick while the Pi aims*)
- [ ] The LRA's driver answers at 0x5A on I2C bus 1, its lines idling at no
  more than 3.3 V (*The LRA driver on the Pi's bus*)
- [ ] The motor runs on a Pi on a host cable (*A vibration motor on a Pi
  on a host cable*)
- [ ] No device runs at power-up with today's software (*Power-up with
  today's software*)
- [ ] Touched to the 5 V test pin, a carrier's drive line runs it
  (*Bench check of a carrier*)
- [ ] 200 kicks leave the aim, every nut and the carrier where they were
  (*Many kicks*)

**Covers**

- [ ] Changing style touches only covers and their bolts (*Changing style
  on an assembled gun*)
- [ ] Each cover's holes line up with the bolts (*A skin's screws line
  up*)
- [ ] The drawer comes out with the covers on (*Battery swap with skins
  on*)
- [ ] HDMI plugs in with the covers on (*Plugging HDMI with covers on*)
- [ ] Accent parts printed in a second colour are held without glue (*A
  two-colour gun*)
- [ ] After a restyle the aim point is unchanged (*Restyling keeps the
  zero*)

**The small gun**

Items without a scenario are bench checks from the change's task list.

- [ ] Both halves print as exported with supports off (*Slicing with
  supports off*)
- [ ] The side switches snap in from outside, and their wires solder in
  place without marking the plastic (*Building it in order*)
- [ ] Each button connects its pin to GND only while pressed, before
  gluing (*A bad joint is found before the glue*)
- [ ] Closed dry, with Wi-Fi already set up: the stream shows, the trigger
  fires, and the trigger held for 5 seconds from power-on opens setup
  (*Setup mode still opens*)
- [ ] Closed dry, nothing rattles, and all three keycaps press freely
  (*Nothing rattles*, *Full travel*)
- [ ] Glued, after 30 minutes of streaming, the shell is no more than
  15 °C above the room: ____ °C
- [ ] Glued, a 30 N pull on the cable below the grip leaves the board
  powered and the cable unmoved (*A pull on the cable*)
- [ ] Ten minutes of streaming on the chosen cable without a brownout
  reset: cable ____
