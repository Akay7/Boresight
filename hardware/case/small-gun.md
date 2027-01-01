# The small gun

A simple gun for a child's hand: the ESP32-CAM in the nose, three Cherry MX
switches with 1u keycaps (the trigger, and two spare buttons on the left
side under the thumb) and a USB cable for power out of the bottom of the
grip, with a capacitor behind the board that carries it through the radio's
bursts. No battery, hub, power switch, plug or screw. It is two halves glued
together, in the Drifter look: a wild west revolver with a fluted cylinder,
a front sight, a claw hammer with the rear sight's notch, and alien veins,
the outside corners of its outline rounded to 4 mm and its grip near an
oval. It is 127 mm long, 105 mm tall and 34 mm wide (36 mm with the side
keycaps), with a 45 mm reach to the trigger (60 to 70 mm on the modular
gun).

The spare buttons' switches lie deep inside, and their keycaps in wells in
the side, with 0.9 mm of room on every side of a cap 18 mm wide and for its
full 4 mm of travel. Keycaps differ: measure yours on its switch, from the
edge the switch rests on to the cap's top. At 17.4 mm it stands 2.2 mm out
of the side; the lowest, at 14.6 mm, sits 0.6 mm below it and still presses.
The tallest it takes is 18.4 mm.

## Get the files

    uv run boresight-case build-small --out dist
    uv run boresight-case build-small my-printer.toml --out dist   # only [printer] is read

This writes `dist/small-esp32-cam/`: `parts/small-left.stl` and
`parts/small-right.stl`, the optional printed caps
`parts/small-trigger-mx.stl` and `parts/small-side-button-mx.stl` (3MF beside
each), `bom.md` and `bom.csv` with the
wiring table, and `exploded.svg`. `build --all` writes it too, so it is in
the CI artifact.

## Print it

First print the fit coupon, and
[set the clearance](README.md#setting-the-clearance) from it. Then print both
halves as exported, with supports off: each lies on its flat outer side with
the seam face up. The pockets and grooves open upward, and the button wells
open onto the bed.

One colour: PETG, which takes the board's warmth better than PLA. For
the Drifter look, use two PLA filaments (never PLA with PETG, they do
not bond): start each half in wood-fill, change to glow-in-the-dark at
0.8 mm and back to wood-fill at 3.0 mm. The cut lines, the eyes and the
chamfered edges then glow, for up to 15 g of glow filament a half. Glow
filament wears out a brass nozzle and wood-fill can clog a 0.4 mm one:
use a hardened nozzle, of the size the wood-fill's maker asks for. Keep
a PLA gun out of hot cars and direct sun.

## The wiring

The steps below solder every wire. To try things out first, see
[Plugs instead of solder](#plugs-instead-of-solder). The connections:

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

## Build it

In this order:

1. Print the fit coupon (`boresight-case coupon`) and try a switch in
   its 14 mm cut-out. If it is tight, file the cut-out: the clearance
   setting does not change it. The ESP32-CAM should drop through its
   frame, and the camera's square body (8.5 mm) through the hole beside
   it: the gun's pockets are the same size. Measure the cable (at most
   4.5 mm thick) and the capacitor (at most 8 mm across and 15 mm long).
   Then print both halves, and clean off anything that sags in the two
   side wells, whose inner ledges print over air.
2. Flash the ESP32-CAM before anything is soldered to it: the project's
   [docs/esp32-cam.md](../../docs/esp32-cam.md#flashing-wiring), "Flashing wiring", has the wiring.
   The USB-serial adapter needs 3.3 V signals, and 5 V for the board's 5V pin: on an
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

## Plugs instead of solder

For experiments, female Dupont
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

## Inside the gun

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

- **Red, in the ramp behind the front sight:** the state of the gun:
  see [What the red LED says](../../docs/esp32-cam.md#what-the-red-led-says).
- **White, low on the left side near the nose:** the bright flash light on
  GPIO4, for experiments. Today's firmware keeps it off, since its light can
  reach the camera. If you use it, make it dim and brief: at full power it
  is too bright to look at and warms the board.

## Good to know

- The two side buttons are set on the PC, in the server's settings file
  (the project's [docs/settings.md](../../docs/settings.md#the-side-buttons), "The side buttons"): unset, A is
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

## What only a printed small gun can confirm

None of this has been printed. Tick these off on a first build. Each item names
the scenario of the specification it confirms; the others are bench checks from
the change's task list.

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
