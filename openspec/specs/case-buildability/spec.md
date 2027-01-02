# case-buildability Specification

## Purpose

Makes sure that each gun the case project ships can really be put
together, wired and used by someone who has only its files and
instructions, and says so plainly when it cannot.

## Requirements

### Requirement: Each gun has one build order
Each gun SHALL have one ordered list of build steps. Every printed part, bought part and lead of a configuration SHALL be placed exactly once, and every soldered or plugged end SHALL be connected exactly once. The parts list and the gun's guide SHALL take their steps from that list.

#### Scenario: A part nobody places
- **WHEN** a part is added to a gun and to no step
- **THEN** the check fails, naming the part

#### Scenario: A part left on the bench
- **WHEN** a part is put together with others and no step puts them in
  the gun
- **THEN** the check fails, naming the part

#### Scenario: The instructions follow the list
- **WHEN** a step's text or order is changed
- **THEN** the parts list changes with it, and the suite fails until the
  gun's guide gives the same steps

### Requirement: Glue and tests come at the right time
In a plan that glues, each glue SHALL come once, after the parts it holds are in, and the glue that closes the gun SHALL come last. Each test the plan needs SHALL be made after the joints it tests. A wire laid into the gun SHALL be there before its end is joined to a part in it.

#### Scenario: Glued before the test
- **WHEN** the step that glues the small gun's halves comes before the last test
- **THEN** the check fails, saying that it cannot be undone

### Requirement: Every part reaches its place
The checks SHALL move each part, with everything already joined to it, along its stated path from outside to its place, past everything fitted before it. No contact SHALL be excused unless it is named, as a press fit or a clip that gives, with the most it may overlap.

#### Scenario: The hub in the receiver
- **WHEN** the modular gun's hub is slid along its rails with its switch,
  LEDs and sockets fitted
- **THEN** the check fails, naming each part that hits the receiver and
  how far from home it does

#### Scenario: A part that overlaps where it rests
- **WHEN** a cut-out is made smaller than the switch that sits in it
- **THEN** the check fails, even though the switch's clips may touch there

### Requirement: Wired parts do not go through closed openings
A part that passes through an opening closed all round SHALL carry only leads whose other end is free, and whose free end fits through that opening.

#### Scenario: A switch wired before it is fitted
- **WHEN** the small gun's steps solder a side switch to the board before
  pushing it into its cut-out
- **THEN** the check fails, naming the switch, the lead and the opening

### Requirement: Hands and tools reach every joint
At each step that drives a screw, holds a nut, pushes a plug, solders a joint or touches a meter to a pin, the space the tool or fingers need SHALL be clear, with the gun as it is at that step.

#### Scenario: A plug behind a bolt
- **WHEN** a plug is to be pushed home where no finger or tool fits beside
  it
- **THEN** the check fails, naming the plug and what is in the way

#### Scenario: No room for solder
- **WHEN** the space beyond a switch's pins is filled
- **THEN** the check fails, naming the switch

### Requirement: Leads reach when they are connected
Each lead's cut length SHALL reach between its two ends where they are at the moment it is connected, with the bends its wires need, and SHALL fold into the space it has in the finished gun. A lead with a set way through the gun SHALL be at least as long as that way.

#### Scenario: A lead cut for the finished gun
- **WHEN** a lead is long enough in the finished gun but goes taut before
  the part it belongs to is seated
- **THEN** the check fails, giving the length it has and the length it
  needs

### Requirement: Wires are checked at their real size
Every wire in a groove, mouth or pocket SHALL be counted at the thickest size the parts list allows, side by side with those that share the space.

#### Scenario: A pinched mouth
- **WHEN** a groove holds its wires but the opening it leads into does not
- **THEN** the check fails, naming the opening, the wires and the room
  they have

### Requirement: Undersides and thin walls really print
A flat underside SHALL count as a bridge only where it is held on opposite sides. One held at one side SHALL be a ledge, with its own smaller limit. No wall or skin SHALL be thinner than the nozzle can lay down, and no feature SHALL start in mid-air.

#### Scenario: A shelf held at one end
- **WHEN** a part has a flat underside 8 mm long that is held at one end
  only
- **THEN** the check fails, giving the part, the place and the length

#### Scenario: A boss cut almost through
- **WHEN** a nut slot leaves a boss joined by walls 0.25 mm thick
- **THEN** the check fails, naming the part and the thickness

### Requirement: What a user does to a finished gun is checked
Each task the instructions give for a finished gun, such as changing cells, charging, plugging in cables, removing the SD card or flashing, SHALL be a list of steps checked like the build, starting from the finished gun.

#### Scenario: A charging port too deep
- **WHEN** a charging port is so deep in the drawer that a plug's body
  meets the drawer before the plug is home
- **THEN** the check fails, giving how far short it stops

### Requirement: The finished gun's room for its user is measured
For each use of a finished gun, the check SHALL measure how much room there
is, print it beside what the use needs, and report a use that has less. The
uses SHALL include the camera's view for every gun; a finger on the trigger,
a thumb on each side button, the cable's way and the sight for the small
gun; and a plug in the charging port of a gun that has one.

#### Scenario: A trigger guard too close
- **WHEN** a finger as thick as the use needs does not fit between the
  trigger and its guard
- **THEN** the check fails, and says how thick a finger fits

#### Scenario: Reading the room
- **WHEN** a gun with no problem is checked
- **THEN** the report still lists each use with its measured room and what
  it needs

### Requirement: Each gun has one netlist
Each gun SHALL have one netlist naming every electrical connection. Each lead's ways, each header pin and each polarity in the parts list and the gun's guide SHALL come from it, and the voltage and current limits it uses SHALL each name their source.

#### Scenario: A lead that disagrees
- **WHEN** a lead's table gives a way a signal that the netlist does not
- **THEN** the check fails, naming the lead and the way

#### Scenario: A wire on the wrong pin
- **WHEN** a soldered wire ends on a pin that does not carry what the
  wire's table says, or on none
- **THEN** the check fails, naming the wire and the pin

#### Scenario: A ground wire left out
- **WHEN** a switch or a board has no way back to ground
- **THEN** the check fails, naming it

#### Scenario: Unmarked polarity
- **WHEN** a battery contact has no mark on the part or in the
  instructions that says which is positive
- **THEN** the check fails, naming the contact

### Requirement: No supported use exceeds a part's limits
In every supported combination of drawer, switch position and USB connection, and in every bench test the instructions give, no pin SHALL see more than its voltage limit, no part more than its current rating, and no supply SHALL feed back into another. No supply SHALL give more than it can, and no part SHALL get less than it needs with its supply at its lowest and the loss in its cable taken off.

#### Scenario: A test that puts 5 V on a 3.3 V pin
- **WHEN** a bench check says to touch a line to 5 V while that line is
  joined to a 3.3 V input
- **THEN** the check fails, naming the instruction and the pin

#### Scenario: Batteries and a host cable together
- **WHEN** a gun's cells are switched on while a USB host powers it
- **THEN** the check fails if current can flow into the host

### Requirement: Cells are protected
Every path from a cell SHALL pass a fuse or a protection circuit rated for its wire before anything that can short it, and a loose drawer SHALL NOT have both poles bare where one metal object can bridge them.

#### Scenario: An unfused drawer
- **WHEN** a drawer joins its cells straight to its contacts
- **THEN** the check fails, naming the drawer

### Requirement: Every check proves it can fail
Each check SHALL have at least one planted fault: a change to the model, the steps or the netlist that it must report. The suite SHALL fail if a check has none, or if a planted fault goes unreported. Each fault the 2026-12-25 reviews confirmed and this capability covers SHALL be one of them.

#### Scenario: A check that passes everything
- **WHEN** a check is changed so that it no longer reports its planted
  fault
- **THEN** the suite fails, naming the check and the fault

### Requirement: Known faults are listed and nothing else passes
A fault that is not yet fixed SHALL be listed with what is wrong and which configurations it affects. The suite SHALL fail on any fault that is not listed, and on any listed fault that no longer occurs.

#### Scenario: A new fault
- **WHEN** a change adds a fault to a gun that already has listed ones
- **THEN** the suite fails, naming only the new one

#### Scenario: A fault that was fixed
- **WHEN** a listed fault no longer occurs
- **THEN** the suite fails until it is taken off the list

### Requirement: A gun with known faults says so
Building a configuration with known faults SHALL print them, and its parts list SHALL open with a warning that names them. The case's README SHALL say at its start which guns can be built today, and the guide of a gun that cannot SHALL open with that warning.

#### Scenario: Building a faulty configuration
- **WHEN** a user builds a gun whose hub is listed as not fitting
- **THEN** the files are written, the command prints the fault, and the
  parts list begins by saying not to build this gun yet and why

#### Scenario: Opening the modular gun's guide
- **WHEN** a reader opens the guide of a gun with known faults
- **THEN** it begins by saying not to build that gun yet, and why

### Requirement: One command reports on a gun
`boresight-case check` SHALL run every buildability check on one configuration, or on all of them, and SHALL list each problem with the step, the parts and the measurement. It SHALL exit with an error if any problem is not a known fault.

#### Scenario: Checking a remix
- **WHEN** a user runs it on a configuration file
- **THEN** it lists each problem by step, marks the known ones, and says
  what it could not check

### Requirement: What a computer cannot judge has a review
The project SHALL keep a review checklist for what the checks cannot settle, and a command that starts independent reviewers with it. The command SHALL run only when the user asks. Each fault a review confirms SHALL become a planted fault, or be recorded as one the checks cannot cover.

#### Scenario: A review finds a new kind of fault
- **WHEN** a reviewer confirms a fault that no check reports
- **THEN** it is added as a planted fault with the check that catches it,
  or to the checklist with why no check can
