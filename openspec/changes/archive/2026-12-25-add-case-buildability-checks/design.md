# Design

## Context

`hardware/case` holds two guns. The modular one is built by `assembly.py`
from `Module`s, with leads from `wiring.py`. The small one is in `small/`.
Both give placed solids, turned into manifold3d meshes for the checks in
`checks.py`, `gun_checks.py`, `keepouts.py` and `small/checks.py`.

What let the faults through:
- Interference is measured only with every part in its final place.
- `press_fits` excuses a pair of parts completely, however much they
  overlap.
- Leads are cut to their path in the finished gun plus 4 mm (`wiring.py`,
  `SLACK`), and the battery and trigger leads must be 60 mm or less.
- Wires that share a groove are drawn on one line.
- The electronics exist only as text: pin names in tuples, a power chain
  in the README, limits nowhere.
- Tests compared formulas with themselves.

The small gun now has first versions of three of these checks
(`assembly_order`, `switch_fits`, `mouths`), with the order fixed in code
rather than read from the steps.

## Goals / Non-Goals

**Goals:**
- one source for what the instructions say and what the checks do;
- every fault confirmed by the 2026-12-25 reviews is caught, or named as
  one a computer cannot catch;
- useful on a remix: `boresight-case check my-gun.toml`;
- the case suite grows by no more than about 2 minutes in CI.

**Non-Goals:**
- fixing the modular gun, or changing how it is held together;
- finding a build order by search: a person writes it, the checks test it;
- strength, heat, glue, print quality and signal timing;
- a circuit simulator: worst-case DC limits only.

## Decisions

### A build plan is a list of steps, each with its own check
`boresight_case.buildability.plan` holds small frozen dataclasses. A plan
is a function of the configuration, in `plans/modular.py` and
`plans/small.py`:

| Step | Says | Checked by |
| --- | --- | --- |
| `Place` | which parts or bench groups, along which straight pieces of path (and a tilt, if any), which named contacts may touch and by how much | motion, openings |
| `Lay` | a lead into its groove from an open side, or threaded by its free end | motion, wires |
| `Join` | a soldered or plugged end | reach, lead length, netlist |
| `Drive` | a screw, its tool and where its nut is held | reach |
| `Fill` | glue or hot glue in a well or on a seam | room |
| `Touch` | a probe, a plug or a fingertip brought to a point | reach |
| `Apply` | what a bench test puts on which net, and what it unplugs first | netlist |
| `Loose`, `Take`, `Offer`, `Unjoin` | a part waiting beside its place, taken out, or held off while its leads are joined | motion, lead length |

A `Place` into any group but the gun is bench work; the group is then placed as one.

Each step has its text. `bom.md` prints the texts, and `test_docs`
compares the README's with them, as the small gun does now. Every part,
lead and lead end of the assembly must appear exactly once.

A service plan (`change cells`, `charge`, `take the SD card out`, `plug
HDMI in`, `flash`) is the same kind of list, starting from the finished
gun.

*Alternatives:* checking the order in code beside the text, as the small
gun does now, was rejected because the two can disagree. Searching for an
order automatically was rejected as slow and hard to explain.

### Motion: swept in steps, with no blanket excuse
A placed group moves back along its path from home in steps of at most
1 mm, against everything already fitted. The first and last contact
distances go into the report. A named contact gives a pair, a reason
(press fit, clip that gives) and a limit in mm³. Clips are left out of the
moving shape and tested as clips: they must meet something behind them.

`press_fits` stays for the older checks, but each pair gains a limit.

### Closed openings are found, not declared
At each step of a sweep, the obstacles are sliced across the direction of
travel. If the moving part's outline lies inside a hole of that slice, it
is passing a closed opening. Then every lead joined to the part must have
a free other end, and the end's envelope must pass the same hole. This is
what catches a switch that was wired too early.

### Reach: envelopes for tools, fingers and plugs
A table in `reach.py` gives each tool's swept shape: a 2.5 mm key, a
screwdriver, a nut spanner, two fingertips, an iron's tip and a meter
probe, and the bodies of USB-C, micro-USB and HDMI plugs. Each has a
source. A `Join`, `Drive` or `Touch` passes if one of its allowed approach
directions is clear from the open air to the joint.

### Lead length is judged when the end is joined
For each `Join`, the lead's other end is where that step has it. The
length needed is the shortest route between the ends round what is
fitted, bounded below by the straight line, plus a bend allowance for the
wire. In the finished gun, the extra must fit the pockets its route
passes. The 60 mm limit in `wiring.py` is not enforced by these checks.
The rework change's spec sets it, so lifting it belongs to the change that
fixes the leads.

A ribbon gets the same check with its own rules: a flat cable folds, and
turns its plane only at a 45° fold.

### Wires as bundles
`leads.py` takes over `BUNDLE` and the rolling-ball test from
`small/checks.py` and runs it along each route's whole length, mouths
included, for the number of wires there and the thickest wire the parts
list allows.

### Bridges, ledges and thin walls
`checks.analyse_overhangs` measures a patch's width and never asks what
holds it. `printing.py` slices just below and just above each flat
underside. What the layer below does not carry is a bridge if it is held
on opposite sides, and a ledge otherwise, measured from its support.
Bridges keep the 10 mm limit; ledges get 1.5 mm, as the small gun already
has. A slice opened by half a nozzle width shows what is too thin.

The rule for bridges in `case-fabrication` stands. This makes the check
apply it, so parts that passed wrongly will now fail and are listed.

### One netlist, checked in every power state
`netlist.py` has nets, parts with typed pins (supply, input, output,
passive, switch, diode, fuse) and limits, each with a source like
`vendor.py`'s. A gun's netlist is a function of its configuration.
`wiring.leads` builds its ways from it.

For each power state (drawer, cell voltage from full to empty, switch,
host cable) and each `Apply` action, voltages are spread through closed
switches and conducting diodes, and the worst-case currents summed. The
checks look for pins over their limit, parts over their rating, a supply
that feeds another, a short, a cell with no fuse, a supply with no path,
and a contact with no polarity mark.

*Alternative:* KiCad and its rule check. It would draw a schematic, but
needs a system package that CI and the user's machine do not have, and its
rules do not know power states. The plan can export the netlist as a table
for `bom.md`, which also fills the missing hub schematic.

### Planted faults are part of each check
Each check is registered with its faults: a name, a change to the meshes,
the plan or the netlist, and the problem expected. One parametrised test
runs them all. A second fails if a registered check has none.

### Known faults are a strict list
`known_faults.toml` holds an id, what is wrong, the configurations, and
the problem it matches. Unlisted problems and stale entries both fail.
`build`, `bom.md` and `check` print the ones that apply. CI still
publishes the files, with the warning at the top of each parts list.

*Alternative:* leaving the suite red until the modular gun is fixed was
rejected: it would block every other change to the repository.

### Which configurations run
Steps depend on a few choices, not on all 103 configurations. The suite
runs one configuration for each distinct step, found by comparing plans.
`check --all` runs every one.

### The review
`hardware/case/REVIEW.md` is the checklist, in four parts: build by hand
from the text alone, electronics, claims against the model, and whether
the checks can fail. The skill `.claude/skills/review-case-build` starts
one read-only reviewer for each part that applies. It is marked so that
only the user can start it, because it is slow and costs much more than
the checks. A person can use the checklist without it.

### What each review finding becomes
The reviews reported these on 2026-12-25. Each was then confirmed as the last
column says.

| Finding | Gun | Check | Confirmed |
| --- | --- | --- | --- |
| Hub: switch, LEDs and sockets hit the receiver sliding in | modular | motion | measured: up to 305 mm³, from either end |
| Start/Select panel: stems hit the wall | modular | motion | measured: stems reach y 19.5, the wall is at 15.5; 24 mm³ from either end |
| Side switches wired before they go through their cut-outs | small | openings | fixed; seen in the old steps |
| Battery and trigger sockets not over the hub board's pads | modular | reach (solder) | measured: the nearer pin is 2.95 mm off the board's face |
| Battery and trigger leads too short to plug in | modular | lead length | measured: the front contact is 26.1 mm from the plug in a straight line, the lead is 25 mm |
| Pi's power plug, retainer and SD card need an order nobody wrote | modular | plan, motion | measured: the sled goes in only from the muzzle, and the retainer cannot follow it in |
| Charging port 7 mm deep | modular | service plan | measured: 7.0 mm, in a 9.6 × 3.9 mm hole |
| Camera ribbon too short for its folds | modular | lead length | estimated by the review, about 49 mm against 38; no ribbon is modelled |
| Cable clamp leaves a 4 mm cable loose | modular | motion (contact expected) | measured: a fixed 5.0 mm gap |
| Wires pinched at the pocket mouths | small | wires | fixed; planted in `test_small` |
| Switch cut-out too small, solder room filled | small | motion, reach | fixed; planted in `test_small` |
| 5 V put on a 3.3 V pin in a bench check | modular | netlist (`Apply`) | read: README, Feedback; the drive line is IO12 or GPIO22 in `wiring.py` |
| Host cable fed from the cells | modular | netlist | read: the hub's 5 V and the Pi's USB port share its 5 V rail, and nothing says to switch the cells off |
| Power switch and motor over their ratings | modular | netlist | the switch's 0.3-0.5 A is from a distributor's listing; task 4.1 finds each limit's source |
| Cells unfused, polarity unmarked, charger pads undocumented | modular | netlist | read: no fuse but the solenoid's, no word on which contact is +, or on B± and OUT± |
| LRA on the ESP32-CAM has no 3.3 V | modular | netlist | read: `FEEDBACK_PINS` wants 3V3, the board lead brings none |
| `[pins]` keys the software refuses | modular | plan text, tested against its loader | run: `ConfigError: unknown key(s) in [pins]: select, start` |
| Test pins said to be behind a cover | modular | reach (probe) | measured: they point to the middle of the gun, behind the hub's plate |
| AA and AAA wires blocked by a solid stop plate | modular | wires | measured: no gap takes a 1.4 mm wire |
| Trigger's switch and plate cannot go in as the README says | modular | motion | measured: 608 mm³ through the slot; the empty plate alone goes in |
| Microswitch plate fits neither its slot nor its switch | modular | motion | measured: 42 mm³ in the slot, and the switch hits its pegs from every side |
| ESP32-CAM cannot go in after the debug board; muzzle ring caught by BOOT | modular | motion | measured on straight paths: 722 mm³ and 19 mm³; tilting not tried |
| Capacitor said to sit across 5V, but no wire brings 5V | modular | netlist | read: the debug plug's pins 3-8 have no 5V |
| Drawer, nose and cover shelves held at one end; pointed crush tubes start in mid-air | modular | printing | task 2.9 measures them |
| Nut bosses joined by 0.25 mm; a 0.01 mm skin in the trigger housings | modular | printing | the skin measured: 0.87 mm³ in the plunger's way; the bosses read: a 6 mm boss with a 5.5 mm slot |
| Bolts 7 mm past the covers; a wrench needed where the README says none | modular | reach | measured: bolts end at y −28.5, covers at −21.6 |
| Push button moves 4.5 mm before it meets its switch | modular | motion (contact expected) | measured: 4.5 mm |
| Contacts and small AA holders held by nothing | modular | motion (contact expected) | measured: the contacts slide 2 mm out of their pockets; the holder slides sideways |
| Cells, wire length and unused sockets wrong in the parts list | modular | plan and netlist against `bom.py` | read in a generated `bom.md` |

Writing the plan found an order that avoids two of these: the hub's bare
plate goes in first and its board after it, and the muzzle ring goes on
before the nose. It also found three faults no review had:

- the hub's two screws are behind the receiver's right wall, out of a
  straight key's reach;
- the board lead's plug scrapes the nose's roof by 0.4 mm;
- the small gun had a 0.2 mm wall at a looser clearance (fixed).

The light guide was reported loose too. It has 0.2 mm of play and cannot
fall out, so it is not listed.

For a review, not a check: a step nobody thought to write, wording that
misleads, part sizes from listings, and how glue, solder and heat behave.

The 2026-12-25 reviews covered the small gun, the modular ESP32-CAM gun
and the modular Pi gun. The small gun
was tested for the two print faults and has neither: its longest ledge is
about 1 mm.

No variant of the modular gun can be built from its README today. The
ESP32-CAM gun on the USB tether is the closest.

## Risks / Trade-offs

- **A plan can be wrong in the same way as the text.** A person writes it.
  → The checks test its geometry, planted faults test the checks, and the
  review builds from the text alone.
- **False alarms** on parts that can be tilted or squeezed in by hand.
  → A step may give a path with a tilt. If only a person can judge it, it
  is listed as a known fault with that reason, never excused silently.
- **Envelopes are guesses** for fingers and generic plugs.
  → Each names its source, and the report says when a result depends on
  one marked as a guess.
- **Slower suite.** → One run per distinct step, cached meshes, coarse
  meshes for the first pass, and the budget above as a test on CI's time.
- **The known list becomes a place to hide faults.**
  → Each one is printed on every build and in the README.

## Migration Plan

1. The framework and the small gun's plan, which must pass.
2. The modular gun's plan and netlist, with today's faults listed.
3. The review checklist and skill.

`small/checks.py` keeps its names until its tests use the framework. To
roll back, remove the package and the `check` command; no printed part
changes.
