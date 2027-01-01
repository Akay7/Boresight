# Tasks

## 1. Purchased parts and layout

- [x] 1.1 Add to `vendor.py`, each with a source:
  - the 1u MX keycap (18 × 18 mm, a typical Cherry-profile height, the stem socket);
  - the USB power cable (USB-A, at most 4 mm across, 24 AWG or heavier power cores, at most 2 m).

  Add 26 AWG silicone wire, glue (2-part epoxy) and grip tape as consumables. Verify the existing vendor tests pass: every envelope is a closed solid and every entry has a source.
- [x] 1.2 Create `boresight_case/small/layout.py` with every dimension from design.md's Layout, in one place:
  - where the board, the bay, the frame, the grip, the trigger and the buttons sit;
  - the pin assignments;
  - the wire size.

  Verify a test that the layout's own figures meet the spec's limits before any solid is built:
  - reach 42–50 mm, grip length 60–70 mm, girth at most 100 mm, envelope within 130 × 125 × 34 mm;
  - the buttons 15–40 mm forward of the grip's back and 0–25 mm above it.

## 2. The halves

- [x] 2.1 Build the outer body in `small/body.py`: nose, chin, frame and the grip at 15°, with flat sides and 45° chamfers on the bed edges, split on y = 0. Verify tests that:
  - each half is one valid solid;
  - each fits a 180 mm bed;
  - each passes the overhang check lying on its outer side.
- [x] 2.2 Cut the board and camera pocket: edge slots, the front parts trapped behind the front wall, the lens notch in each half. Verify tests that:
  - the ESP32-CAM and OV2640 don't interfere with either half;
  - moved 1 mm along ±x, ±y or ±z, the board collides with a half;
  - the OV2640's view frustum touches neither half.
- [x] 2.3 Cut the trigger cut-out (two 7 × 14 mm notches in a 1.5 mm lip) and the housing's pocket, with the switch turned so its clips face ±y. Verify tests that:
  - the switch and keycap don't interfere;
  - the switch, moved 1 mm, collides;
  - at the end of the keycap's travel, the housing bears on the lip in both halves;
  - the keycap's travel sweep clears both halves.
- [x] 2.4 Cut the two button pockets in the left half, with the stem holes through its outer wall, and add the backing bosses on the right half. Verify tests that:
  - each button stands 0.8–1.5 mm proud;
  - moved 1 mm, each collides;
  - each one's travel sweep clears;
  - the halves still pass the overhang check.
- [x] 2.5 Add the three locating pegs and their holes, sized from the clearance setting. Verify tests that:
  - the halves closed on the pegs meet over the whole seam with no step greater than the clearance;
  - raising the clearance by 0.1 mm opens every pocket and peg fit by that amount;
  - every check still passes.

## 3. Wires and cable

- [x] 3.1 Define the wire paths in `small/assembly.py` (trigger, button A, button B, the GND chain, cable 5 V and GND) with a 4 mm minimum bend, and cut their U-grooves in the left half's seam face. Verify tests that:
  - every wire's swept solid lies inside its tube and touches no other part;
  - every groove is open on the seam face;
  - only IO13, IO14, IO15, 5V and GND are wired, all on header pins at the camera end.
- [x] 3.2 Route the cable's tube from the grip's bottom face to the bay, as a press fit on the jacket (6.2 and 6.5 set the final route). Verify a test that the path enters at the bottom face and turns at least 180° in total before the board.
- [x] 3.3 Add the antenna check for the small gun. Verify that a test finds no switch, button, wire or cable within 10 mm of the antenna box, and that a wire moved into that zone makes it fail.

## 4. Build, parts list and drawing

- [x] 4.1 Write `small/output.py`:
  - the two halves with print settings (PETG recommended, 4 perimeters, 25% infill);
  - what to buy, with the wiring table: each wire's ends, pin and cut length (path plus 10 mm, rounded up to 5);
  - the consumables;
  - the assembly order from design.md.

  Verify tests that:
  - the list names only the spec's parts;
  - it has no screw, nut, bolt or washer;
  - adding an unlisted part to the assembly fails the build, naming it.
- [x] 4.2 Add the exploded drawing, with the halves apart along y and the parts between them. Verify a test that the SVG is written and names both halves.
- [x] 4.3 Add `boresight-case build-small [config.toml] [--out dist]`, which reads only `[printer]`, runs every small-gun check and fails naming the part. Make `build --all` also write `small-esp32-cam/`. Verify CLI tests that:
  - `build-small --out <tmp>` writes the two halves (STL and 3MF, resting on the bed), `bom.md`, `bom.csv` and `exploded.svg`;
  - `build --all --dry-run` lists the small gun.
- [x] 4.4 Add the small gun's section to `hardware/case/README.md`:
  - what to print and buy;
  - the assembly order, with the dry test before the glue;
  - flashing before assembly, and setup by holding the trigger;
  - that the spare buttons do nothing until a firmware change;
  - adult supervision for the cable;
  - the IO15 note.

  Verify `test_docs` checks the section's commands and file names against the CLI and the build output.
- [x] 4.5 Confirm that CI's case job publishes `small-esp32-cam/` in the case artifact with no new step, and that no mesh is committed. Verify by running `uv run boresight-case build --all --out dist` locally, checking that `dist/small-esp32-cam/` holds the halves, parts list and drawing, and checking that `git status` shows no generated file.

## 5. Integration

- [x] 5.1 Run the full case suite, ruff and `openspec validate add-small-kids-gun --strict`. Verify all pass and the modular case's checks are unchanged.
- [ ] 5.2 Hardware: print both halves in PETG, wire them and run the dry test. Record the results in the README's checklist. Verify each:
  - the stream shows;
  - the trigger fires;
  - setup opens with the trigger held for 5 seconds from power-on;
  - nothing rattles in the closed halves;
  - the trigger and buttons press freely.
- [ ] 5.3 Hardware, on the glued gun, recording the results in the README's checklist. Verify each:
  - after 30 minutes of streaming, the shell is no more than 15 °C above room temperature;
  - a 30 N pull on the cable below the grip leaves the board powered and the cable unmoved;
  - no brownout reset occurs during 10 minutes of streaming on the chosen cable.

## 6. Cherry MX side buttons

- [x] 6.1 Replace the side buttons' tactile switches with MX switches and 1u keycaps, sunk in wells in the left half, their bodies and pins in pockets across the seam. Verify tests that:
  - only the keycaps' tops stand 0.8–1.5 mm proud, and the gun stays within 34 mm;
  - neither switch can move 1 mm;
  - each keycap's 4 mm travel clears the body;
  - the parts list buys three switches and three keycaps and no tactile switch.
- [x] 6.2 Route the cable through the trigger guard and up the chin into the bay, and reroute the wires round the new pockets. Verify:
  - the wire, cable, antenna and bend tests still pass;
  - the cable still turns at least 180° before the board.
- [x] 6.3 Let the overhang check allow ledges no wider than 1.5 mm for the small gun only. Verify tests that:
  - the halves pass;
  - a 3 mm ledge is still caught;
  - the modular case's parts are checked exactly as before.
- [x] 6.4 Update the README's small-gun section and the parts list's notes for the MX side buttons. Verify `test_docs`, the full suite and `openspec validate --strict` pass.

- [x] 6.5 Correct what an independent check of the README found. Verify tests that:
  - every part goes in, in the stated order, and a blocked way in is caught;
  - each groove holds all its wires side by side;
  - the cable bends no tighter than 10 mm;
  - the README and the parts list give the same steps, and the hold time is the firmware's.
- [x] 6.6 Correct what its second look found. Verify tests that:
  - each bundle passes into the side switches' pockets, and a pinched mouth is caught;
  - a cut-out too small, and solder room filled in, are caught;
  - two glue wells round the cable in the grip are open, and a closed one is caught.

## 7. The capacitor

- [x] 7.1 Add a 470-1000 uF capacitor across the board's 5V and GND, in a pocket behind the bay. Verify tests that:
  - it cannot move 1 mm, and keeps 10 mm from the antenna;
  - its legs reach the two pins with no wire added, and carry 5V and GND;
  - at least 1.2 mm of wall is left between its pocket and the wires' groove, and 2 mm above it;
  - the steps say which leg goes where, and measure the cable first;
  - every check passes at 0.25 and 0.35 mm clearance.

- [x] 7.2 Correct what the review of 2026-12-25 found in the steps, the wiring table and the parts list: the cable measured before it is soldered, which GND pin, the server's token, the charger, the bridges the multimeter looks for, the setup hold, the tools, and the warnings before the glue. Verify that `test_docs` and the full suite pass.

## 8. The camera's place and the front sight

- [x] 8.1 Bring the nose's face to 1 mm ahead of the lens and open the hole 15 degrees wider than the view each way. Verify the view check passes with 14 degrees to spare, and a test that the lens is 0.5 to 1.5 mm behind the nose.
- [x] 8.2 Replace the full-width hump over the nose with a front sight: a narrow blade on the seam with 45-degree sides. Verify a test of its height and width, and that both halves still print without support.

## 9. A rounder grip, and room for a finger

- [x] 9.1 Round the grip to near an oval, no steeper than 45 degrees to the bed. Verify the girth stays under 100 mm and both halves still print without support.
- [x] 9.2 Measure the room for the camera's view, a finger, a thumb, the USB cable and the front sight in `boresight-case check --small`. Verify a planted fault for each is caught.
- [x] 9.3 Lengthen the trigger opening from 14.9 to 17 mm ahead of the keycap, the cable and the guard moved forward with it, and raise the sight above the hammer. Verify that every check passes at 0.25 and 0.35 mm clearance.

## 10. The board's pins where they are

- [x] 10.1 Put the ESP32-CAM's first pin 4.7 mm from its 5V end, as the datasheet's drawing has it (3.8 to 5.3 mm in six published footprints), not 1.35 mm. Deepen the wiring bay for the header and bring the capacitor nearer the pins. Verify a test of the pins' place, and that every gun's checks pass.

## 11. The rear sight, and the cable's channel open to the end

- [x] 11.1 Cut a notch in the hammer's top as the rear sight. Verify a test of its size and the light beside the blade, that `check --small` finds at least 3 mm of the front sight in it, and that both halves still print without support.
- [x] 11.2 Run the cable's groove on into the wiring bay: it stopped 0.7 mm short, with plastic across it. Verify a test that every channel is open into the room at its end, and a planted fault for the web.

## 12. Room for the header's solder

- [x] 12.1 Open the board's pocket 2 mm deep in front of the header's first five pins, beside the card slot: there was 0.2 mm, and the solder joints stand about 1.5 mm out of the camera side. Verify that the `room` check covers those joints, with a planted fault, and that both halves still print without support.

## 13. Room for plugs at the board, for experiments

- [x] 13.1 Deepen the space behind the board from 14 to 21 mm behind the six header pins the gun uses, so that a Dupont plug and its wire's bend fit on each. Verify that the `room` check covers each plug, with a planted fault, that the capacitor still cannot move, that at least 1.2 mm of wall is left round the new space, and that both halves still print without support.
- [x] 13.2 Tell in the README how to wire the gun with plugs. Verify a test that the extra wire length it gives is enough.

## 14. The board held still, and its lights in sight

- [x] 14.1 Put solid stops behind the board's two upper corners and ridges in its slot that squeeze it by 0.05 mm on each face. Verify a test that it is gripped in the open left half and in the closed gun, and that both halves still print without support.
- [x] 14.2 Cut a window for the red status light in the ramp behind the front sight, and one for the white flash light in the left side. Verify that `check --small` finds a clear way for each light, with a planted fault for each.

## 15. The real board's parts, not a plain slab

- [x] 15.1 Put the parts that stand out of the real ESP32-CAM, its camera and the MX switch into the models, from published drawings and photos. Verify that the old halves then fail, in 16 places.
- [x] 15.2 Give each of them room: the lens's ring, the reset button, the white light, the card slot, the parts beside the module, 2.4 mm solder joints, a cable up to 4.5 mm and a capacitor up to 8 x 15 mm. Verify that `check --small` passes at 0.25 and 0.35 mm clearance, and that boards 39.8 to 40.7 mm long are gripped.
- [x] 15.3 Hold the camera with 1 mm of foam on the card slot, and tell the builder to leave the memory card out. Verify the check that nothing rattles covers the camera.

## 16. The same faults in the modular gun

- [x] 16.1 Clear the ESP32-CAM's parts, the lens's ring and the light guide in the nose, guide the board sideways, open the view to 14 degrees to spare, and free the debug plug's pin 8, the reset on some boards. Verify tests for each, and that no gun has a new problem.
- [x] 16.2 Correct the way the board goes into the nose. Verify that a free search finds that way in, with the camera on.
- [x] 16.3 Deepen the trigger housing by 1 mm for the solder on the switch's pins.
- [x] 16.4 Put the Pi cameras' holes, board and heights, the Pi's antenna and its processor where the official drawings have them. Verify that the camera module's posts clear the upper bolt, and that both cameras see out.

## 17. The parts as measured by hand

- [x] 17.1 Take the measured sizes into the models: a board 27.3 mm wide, and a keycap whose top is 17.43 mm above the plate. Verify that both guns pass with a board up to 27.4 mm wide.
- [x] 17.2 Sink the side switches to the seam and the trigger switch 3.6 mm deeper, so that only the keycaps show, with wells for a skirt that comes to 1 mm from the plate when pressed. Verify that the finger's 17 mm of room is kept, and that keycaps from 14.6 to 18.4 mm fit.

## 18. Room round the side keycaps

- [x] 18.1 Widen the side wells from 0.25 to 0.9 mm round the keycap and leave 0.5 mm under it when pressed. Verify with a check that asks for this room, with a planted fault for a tight well and for a shallow one, that both halves still print without support, and that the wires' grooves keep a wall to the wells.

## 19. Printed caps for the switches

- [x] 19.1 Add a printed trigger and a smaller printed side button for the MX switches, each in its own file, written by `build-small`. Verify that they print without support, take the stem, clear the housing and both halves through the whole travel, and that a cap too big and one that hangs are caught.
- [x] 19.2 Make the caps' post small enough for a box switch too, give each cap a stem clearance in `[printer]`, and write a stem coupon with both kinds of post at five clearances. Verify that the posts go into both switches, that the coupon's posts are the caps' own, and that it prints without support.

## Workflow follow-up

- A separate firmware and server change gives the spare buttons actions and allows IO15 as a button pin.
- Archive this change once the hardware checks pass.
