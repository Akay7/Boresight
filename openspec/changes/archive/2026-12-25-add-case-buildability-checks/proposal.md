# Proposal

## Why

The case's checks look only at the finished gun, never at how it gets
built. On 2026-12-25, independent reviews found faults in both guns that
every test had passed: a hub that cannot slide into its receiver, switches
that had to go in after they were wired, wires pinched where grooves meet
pockets, a charging port too deep for a plug, and a bench check that puts
5 V on a 3.3 V pin. The small gun's were fixed by hand; the next change to
either gun could bring the same kind back.

## What Changes

- **Build order as data.** Each gun has one list of steps: what goes in,
  from where, what is soldered or plugged when, what is tested. The
  checks move every part along its path past what is already fitted.
  The parts list and the README take their steps from the same list.
- **Reach and room.** At each step, the tool, fingers, plug or soldering
  iron it needs must reach. Leads must be long enough to be connected at
  the moment they are, not only in the finished gun. What a user does to a
  finished gun (change cells, charge, take the SD card out, flash) is
  checked the same way.
- **Real wires.** Every wire is counted and sized side by side, through
  every groove and mouth.
- **Honest print checks.** Today any flat underside up to 10 mm wide
  passes as a bridge, even when only one end is held, and walls too thin
  to print pass too. Both are checked properly.
- **Electronics as data.** One netlist for each gun, with each part's
  voltage and current limits and their sources. The checks look for
  over-voltage, back-feeding, overloaded parts, unfused cells and unmarked
  polarity, in every way the gun can be powered and in every bench test
  the instructions ask for.
- **Planted faults.** Every check has at least one fault it must catch,
  and a check without one fails the suite.
- **Known faults, listed.** Today's modular gun fails these checks, and
  this change does not fix it. Its faults go in a list that lets CI pass,
  but only for exactly those faults, and that is printed in the parts list
  and the README so nobody builds from them unaware.
- **A review checklist and command**, for what a computer cannot judge.
  It starts independent reviewers with a fixed checklist, and only when
  the user asks for it.

The modular case keeps its screws and its design. Fixing the faults the
framework lists is a separate change.

## Capabilities

### New Capabilities
- `case-buildability`: how the project knows that a gun can be put
  together, wired and used from its own instructions. It covers the build
  order, reach, wires, electronics, planted and known faults, and the
  review.

### Modified Capabilities
(none)

`add-small-kids-gun` and `rework-case-bones-and-modules` are both still
open and edit the other case specs. This change adds its own capability
beside them, and their requirements stand.

## Impact

- **New code:** a `boresight_case.buildability` package, a build plan and a
  netlist for each gun, and their tests.
- **Changed code:**
  - the small gun's own order, mouth and solder-room checks move onto the
    framework;
  - `bom.py` and `small/output.py` print steps and known faults;
  - `wiring.py` gives each lead's nets;
  - a `boresight-case check` command.
- **Docs:** the case README's build steps come from the plans. It gains the
  modular guns' build order, which it does not have today.
- **CI:** no new job. The checks run in the case suite, which gets longer.
- **New files for the review:** `hardware/case/REVIEW.md` and a project
  skill.
- **Not changed:** the shape of any printed part, firmware, server.
