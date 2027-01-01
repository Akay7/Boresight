# Spec Delta

## Purpose

A small, sealed ESP32-CAM gun for a child's hand: two glued halves holding
the camera board, a Cherry MX trigger, two spare buttons and a USB power
cable, with every wire inside, printed without support.

## ADDED Requirements

### Requirement: The small gun holds only what it needs
The small gun SHALL contain exactly:
- an AI-Thinker ESP32-CAM;
- one plate-mount MX switch with a standard 1u keycap as the trigger;
- two more plate-mount MX switches, each with a standard 1u keycap, as spare buttons;
- a USB power cable;
- a 470-1000 uF capacitor across the board's supply;
- wire, glue, hot glue, and optionally tape.

It SHALL have no battery, regulator, hub board, power switch, plug or socket.

#### Scenario: The parts list
- **WHEN** the small gun is built
- **THEN** its parts list names the two printed halves and, to buy, only
  the board, three MX switches with their keycaps, the cable and the
  capacitor, plus
  wire, glue and tape as consumables

#### Scenario: A part outside the list
- **WHEN** a part not in that list is added to the small gun's assembly
- **THEN** the build fails, naming the part

### Requirement: The small gun fits a child's hand
The small gun SHALL be sized for a hand of about 6 to 10 years old:
- the reach SHALL be 42–50 mm, from the grip's back to the keycap's face;
- the trigger opening SHALL have at least 17 mm ahead of the keycap;
- the grip SHALL be rounded across, with no 90-degree edge along it;
- the grip SHALL be 60–70 mm long, with a girth of no more than 100 mm;
- the whole gun SHALL fit within 130×125×36 mm, side keycaps included.

#### Scenario: Measured on the model
- **WHEN** the reach, the grip's length and girth, and the overall size
  are measured on the built assembly
- **THEN** each is within its limit

### Requirement: The small gun is two halves that print without support
The body SHALL be two halves split down its middle. Each SHALL be
exported lying on its outer side with the seam face up, so that every
pocket and groove opens upward, or opens onto the bed. In that
orientation, no downward face SHALL be steeper than 45° from vertical,
except bridges no longer than 10 mm, ledges no wider than 1.5 mm (where a
switch's housing rests on its plate) and the faces on the bed.

#### Scenario: Slicing with supports off
- **WHEN** either half is sliced with supports disabled
- **THEN** the slicer reports no unsupported overhang beyond the allowed
  bridges

#### Scenario: A steep overhang is caught
- **WHEN** a half is changed to have a 60° overhang that is not a bridge
- **THEN** the overhang check fails, naming the half

### Requirement: Each half fits the bed and is exported ready to print
Each half, in its print orientation, SHALL fit the configured print
volume, 180×180×180 mm by default, and SHALL be exported as STL and 3MF
already resting on the bed in that orientation. The fits SHALL come from
the configured clearance setting.

#### Scenario: Loading a half
- **WHEN** a user drops a half into a slicer
- **THEN** it lies on its outer side, seam face up, within the bed

#### Scenario: A printer that prints tight
- **WHEN** the clearance setting is raised by 0.1 mm and the gun rebuilt
- **THEN** every pocket and peg fit opens by that amount and every check
  still passes

### Requirement: The halves are joined by glue alone
The halves SHALL be held together only by glue on the seam faces, and
optionally by tape wrapped round the grip. The small gun SHALL have no
screw, nut, bolt or printed clip. Printed pegs on one half SHALL enter
holes in the other, only to line the halves up while the glue sets.

#### Scenario: No fasteners
- **WHEN** the small gun's parts list is produced
- **THEN** it lists no screw, nut, bolt or washer

#### Scenario: The halves line up
- **WHEN** the halves are closed on their pegs
- **THEN** their seam faces meet over their whole outline with no step
  greater than the clearance setting

### Requirement: Every part is trapped between the halves
Once the halves are closed, each of the following SHALL sit in pockets that hold it on every side:
- the board;
- the camera, with a pad of soft foam between it and the board's card slot;
- the trigger switch;
- the two spare buttons' switches;
- the cable;
- the capacitor.

Each SHALL be able to move no more than the clearance setting, with no glue on the board or a switch. A switch's own mounting clips may grip its cut-out.

#### Scenario: Nothing rattles
- **WHEN** each enclosed part is moved 1 mm in any direction from where
  it sits in the closed assembly
- **THEN** it collides with a half

#### Scenario: The trigger switch takes the press
- **WHEN** the keycap is pressed to the end of the switch's travel
- **THEN** the switch's housing bears on its cut-out's edges in both halves,
  not on the board or a wire

### Requirement: Every wire runs inside the body
Every wire SHALL run from where it is soldered to where it ends inside a tube formed by grooves in the two seam faces. No wire SHALL be outside the body except the cable below the grip. Each tube SHALL hold every wire that shares it side by side, plus the clearance setting, for wire up to 1.6 mm across. No wire SHALL bend tighter than a 4 mm radius.

#### Scenario: Wires in their tubes
- **WHEN** each wire's path is checked against the closed halves
- **THEN** it lies wholly inside its tube and touches no other part

#### Scenario: Wires that share a groove
- **WHEN** the wires that share a groove go from it into a side switch's
  pocket
- **THEN** the opening passes all of them together, and a build in which
  it does not fails

#### Scenario: A wire laid in its groove
- **WHEN** a builder lays the wires before closing the halves
- **THEN** every wire's groove is open on the seam face of one half, so
  no wire has to be threaded through a closed hole

### Requirement: The cable leaves the bottom of the grip and cannot pull out
The USB cable SHALL enter the gun through the bottom of the grip and run to the board in a tube whose bends total at least 180°, none tighter than a 10 mm radius. Hot glue in at least two wells in the grip SHALL lock its jacket to one half, so that a pull does not reach the solder joints whatever the cable's diameter.

#### Scenario: The cable's path
- **WHEN** the cable's path is checked on the model
- **THEN** it enters at the grip's bottom face and turns at least 180°
  in total before the board

#### Scenario: A pull on the cable
- **WHEN** a glued gun's cable is pulled with 30 N below the grip
- **THEN** the board keeps power and the cable does not move in its tube

### Requirement: The small gun can be put together as its steps say
The parts list SHALL give the assembly order, and every part SHALL be able to go in, in that order, in a straight line from an open side. The side switches SHALL go in bare, before anything is soldered to them, and their pins SHALL be within reach of an iron from the open seam side. The README SHALL give the same steps.

#### Scenario: Building it in order
- **WHEN** each part is moved into its place on the model, in the order
  the steps give
- **THEN** it meets no half and no part already fitted, and the right half
  closes over them all

#### Scenario: A switch that does not fit
- **WHEN** a switch's cut-out is made smaller than the switch, or the room
  beyond its pins is filled
- **THEN** the build fails, naming the switch and the half

#### Scenario: A bad joint is found before the glue
- **WHEN** a builder follows the steps with a bad joint on either spare
  button, the trigger or the cable
- **THEN** the multimeter check or the dry test finds it before the step
  that glues the halves

### Requirement: The small gun uses the existing pins
The wiring SHALL be:
- the trigger between IO13 and GND;
- the spare buttons between IO14 and GND, and between IO15 and GND;
- the cable's 5 V and GND cores on the board's 5V and GND pins;
- the capacitor across the same two pins, its negative leg on GND.

No other pin SHALL be wired. Every wire SHALL solder to the header pins at the board's camera end, away from the antenna.

#### Scenario: The wiring table
- **WHEN** the small gun's parts list is produced
- **THEN** its wiring table gives each wire's and each capacitor leg's two ends, its pin and its
  cut length, and only IO13, IO14, IO15, 5V and GND appear

#### Scenario: The capacitor's polarity
- **WHEN** a builder reads the step that solders the capacitor
- **THEN** it says which leg goes to GND and which to 5V, and has the
  cable's polarity measured first

#### Scenario: Setup mode still opens
- **WHEN** a built small gun is powered with the trigger held down
- **THEN** the unchanged firmware opens setup mode as on any other gun

### Requirement: The spare buttons are on the left side
Both spare buttons SHALL be on the left side, above the grip, within reach of a right hand's thumb. Each SHALL be an MX switch wholly inside the gun, with only its keycap in a well in the side. A keycap whose top is 17.4 mm above the switch's plate SHALL stand 0.8–2.5 mm proud, one of 18.4 mm at most 3.3 mm, and one of 14.6 mm SHALL sit no more than 1 mm below the side. Its full travel SHALL clear the body. Until the firmware gives them actions, pressing them SHALL do nothing.

#### Scenario: Buttons within the thumb's reach
- **WHEN** the buttons' positions are measured on the model
- **THEN** each is within 15–40 mm forward of the grip's back and 0–25 mm
  above the grip's top

#### Scenario: A press with today's firmware
- **WHEN** a spare button is pressed on a gun running today's firmware
- **THEN** nothing is sent and the gun keeps working

### Requirement: The camera sees out unobstructed
The camera's field of view, from the lens out past the front, SHALL be
clear of both halves, with at least 14 degrees to spare each way for a
camera that sits askew. The lens's front SHALL be 0.5 to 1.5 mm behind the
nose's front face. The board SHALL stand upright with the camera at the
top and the antenna at the bottom.

#### Scenario: The view
- **WHEN** the OV2640's view cone, 14 degrees wider each way, is checked
  against the closed halves
- **THEN** no printed part is in it

### Requirement: The small gun has a front and a rear sight
A front sight SHALL stand on the seam over the nose, at least 6 mm above
the top of the gun and at most 5 mm wide along its top. It SHALL be rounded
in the side view like the rest of the outline. The rear sight SHALL be a
notch in the hammer's top, on the seam. At least 3 mm of the front sight
SHALL be in sight through it to an eye level with the front sight's top,
with light on both sides of the blade.

#### Scenario: Looking along the gun
- **WHEN** the closed gun is seen from behind
- **THEN** the front sight is a narrow blade in the middle, not a ridge across
  the gun's whole width

#### Scenario: Aiming
- **WHEN** an eye behind the hammer is level with the front sight's top
- **THEN** the blade shows in the notch, with a gap on each side to centre it by

### Requirement: The board can be plugged in for tests
Behind the board there SHALL be room for a Dupont plug and its wire's bend on
each header pin the gun uses.

#### Scenario: Trying the gun before soldering the board
- **WHEN** a builder connects the board with female Dupont wires
- **THEN** the halves close over the plugs

### Requirement: The board is held still and its lights show
The gun SHALL grip the ESP32-CAM in its slot on both faces, near its upper and
lower edges, so that it neither rattles in the closed gun nor falls out of the
open left half, and SHALL back its two upper corners against the pull of a
plug. Its red status light SHALL show through a window that the one who aims
can see, and its white flash light through a window in the side.

#### Scenario: Pulling off a plug
- **WHEN** a builder pulls a Dupont plug off the header with the gun open
- **THEN** the board rests on the stops behind it and stays in its slot

#### Scenario: Reading the gun's state
- **WHEN** the closed gun streams, or meets an error
- **THEN** the red light's pattern can be seen from behind the gun

### Requirement: The board's real parts have room
The checks' model of the ESP32-CAM SHALL hold the parts that stand out of the
real board: the reset button, the parts beside the module, the white light, the
header's solder joints and the ring round the lens. None of them SHALL touch a
half, for boards 39.8 to 40.7 mm long. The gun SHALL have no memory card, and
its instructions SHALL say so.

#### Scenario: A real board in the printed gun
- **WHEN** the board and its camera are laid into the left half and the halves
  closed
- **THEN** nothing but the ridges that grip its edges touches the board

### Requirement: Metal stays clear of the antenna
No metal part SHALL be within 10 mm of the ESP32-CAM's antenna:
- the three switches;
- the capacitor;
- any wire or the cable.

#### Scenario: The antenna zone
- **WHEN** the antenna check runs on the small gun
- **THEN** no switch, button, wire or cable is in the zone

### Requirement: The trigger and buttons move freely
Each of the three keycaps' full travel SHALL clear both halves and every
other part. A keycap 18 mm wide SHALL have at least 0.8 mm of room on every
side, at rest and pressed, and at least 0.4 mm under it when pressed.

#### Scenario: Full travel
- **WHEN** each keycap is swept through its travel
- **THEN** the sweep touches no printed part

#### Scenario: Room for a real print
- **WHEN** each keycap is swept through its travel 0.8 mm to each side, and
  0.4 mm past its end
- **THEN** the sweep touches no printed part

### Requirement: Printed caps can replace the keycaps
The small gun SHALL come with two optional printed parts that push onto the
stem of an MX switch: a trigger with a curved blade, and a side button at most
16 mm wide, used twice. Each SHALL print without support, SHALL clear the
switch's housing when pressed, and SHALL have the same room in the gun as a
keycap. The gun SHALL still take bought keycaps.

Their posts SHALL go into a plain MX switch and a box switch. The gap round
the stem SHALL be a printer setting for each of the two parts, and the
`coupon` command SHALL also write a print with the posts of both, each the
way it prints in the cap, at a range of marked gaps.

#### Scenario: Printed caps in the gun
- **WHEN** each printed cap is swept through its switch's travel in the
  closed gun
- **THEN** it keeps the keycaps' room to both halves

#### Scenario: Tuning the caps to a switch
- **WHEN** a user finds the marked post that grips the switch and sets that
  part's stem clearance to it
- **THEN** `build-small` writes the cap with the same post

### Requirement: One command builds the small gun
`boresight-case build-small`, given an optional configuration file for the printer settings, SHALL write:
- both halves as STL and 3MF;
- a printed trigger and a printed side button for the MX switches, each in a
  file of its own;
- a parts list with the wiring table and the assembly order;
- an exploded drawing.

`boresight-case build --all` SHALL also write the small gun, under `small-esp32-cam/`.

#### Scenario: Building it
- **WHEN** a user runs `boresight-case build-small --out dist`
- **THEN** `dist/small-esp32-cam/` holds the two halves, the printed caps,
  the parts list and the drawing

#### Scenario: With the library
- **WHEN** `boresight-case build --all` runs
- **THEN** its output holds `small-esp32-cam/` as well as the parts
  library

### Requirement: CI publishes the small gun
CI SHALL build the small gun on each run and publish it in the case
artifact with the parts library. Its meshes SHALL NOT be committed.

#### Scenario: Downloading it
- **WHEN** a builder downloads the case artifact from a CI run
- **THEN** it contains the small gun's halves, parts list and drawing
