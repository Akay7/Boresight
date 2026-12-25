# Tasks

## 1. Findings and warnings first

- [x] 1.1 Confirm each finding in design.md's table against the model, the firmware or a datasheet, and mark any that is wrong. Verify that each row says how it was confirmed.
- [x] 1.2 Say in `hardware/case/README.md` which guns can be built today, and warn against the instructions that can damage a board or a cell. Verify a `test_docs` test that the warning is there while the list of known faults is not empty.

## 2. The framework

- [x] 2.1 Add `boresight_case/buildability/plan.py` with the steps in design.md, and the rule that every part, lead and lead end is used exactly once. Verify tests that a missing part, a part placed twice and an unjoined end each fail by name.
- [x] 2.2 Add the registry of checks and planted faults. Verify tests that a check with no fault fails the suite, and that a fault its check misses does too.
- [x] 2.3 Add `known_faults.toml` and its matching. Verify tests that an unlisted fault fails, that a listed one passes and is printed, and that a stale entry fails.
- [x] 2.4 Add motion: sweeps with named contacts and limits, and clips tested as clips. Give every `press_fits` pair a limit. Verify tests that:
  - a part that overlaps where it rests is caught;
  - a contact past its limit is caught;
  - the report gives the distance from home.
- [x] 2.5 Add closed openings, found from slices. Verify tests that a wired switch through a cut-out is caught, that a bare one passes, and that a lead with a free, small enough end passes.
- [x] 2.6 Add reach, with the tools', fingers' and plugs' envelopes and their sources. Verify a planted fault for each kind of tool.
- [x] 2.7 Add lead length at the moment of joining, and the ribbon's folding rules. Verify tests that a lead cut for the finished gun only is caught, with the length it needs.
- [x] 2.8 Move the bundle check out of `small/checks.py` and run it along whole routes. Verify that the small gun's old mouth, without its recess, is caught.
- [x] 2.9 Add `buildability/printing.py`: bridges held on opposite sides, ledges, thin walls and features that start in mid-air. Verify tests that an 8 mm shelf held at one end and a 0.25 mm wall are caught, that a 9 mm bridge passes, and that both small-gun halves pass.

## 3. The small gun on the framework

- [x] 3.1 Write `plans/small.py` from the steps in `small/output.py`, and print the parts list from it. Verify that `bom.md` and the README still give the same nine steps, and that every step passes.
- [x] 3.2 Replace `assembly_order`, `switch_fits` and `mouths` with the framework's checks. Verify that each fault their tests plant is still caught, and one more: the old order, with the side switches wired first.

## 4. Electronics

- [x] 4.1 Add `buildability/netlist.py`: nets, typed pins, limits with sources, power states and worst-case spreading. Verify unit tests on small circuits for over-voltage, back-feed, a short, an overloaded part and an unfused cell.
- [x] 4.2 Write the small gun's netlist and check its wiring table and README pins against it. Verify that it passes, and that a swapped pin is caught.
- [x] 4.3 Write the modular gun's netlist for both boards, every drawer and every feedback device, and build `wiring.leads` from it. Verify that:
  - every lead's ways are unchanged, except where the netlist shows a mistake, which is listed;
  - each electrical finding in design.md's table is reported.
- [x] 4.4 Print the hub's connections from the netlist in the modular parts list. Verify that every pin of every hub part appears once.

## 5. The modular gun's plan

- [x] 5.1 Write `plans/modular.py` for the standard ESP32-CAM gun, the best order the present parts allow. Verify that every failing step is a confirmed finding, and list it.
- [x] 5.2 Extend it to the Pi kit, the barrel counts, both triggers, every drawer, the feedback devices, the buttons and a build without covers. Verify that every part of all 103 configurations is placed once.
- [x] 5.3 Write the service plans: change cells, charge, plug in HDMI and USB, take the SD card out, flash, and each bench test the README asks for. Verify that the charging port and the 5 V bench check are reported.
- [x] 5.4 Run one configuration for each distinct step. Verify that the case suite takes no more than about 2 minutes longer in CI.

## 6. Command and documents

- [x] 6.1 Add `boresight-case check [config.toml] [--all]`. Verify CLI tests for a clean gun, a gun with known faults and a gun with a new fault, and their exit codes.
- [x] 6.2 Print known faults from `build` and at the top of each parts list. Verify tests for a faulty and a clean configuration.
- [x] 6.3 Take the modular README's build steps from the plan, and replace the instructions the netlist rejects. Verify that `test_docs` compares them.

## 7. The review

- [x] 7.1 Write `hardware/case/REVIEW.md`: the four parts in design.md, what the checks already cover, what they cannot, and how to record a finding. Verify that every finding in design.md's table that no check covers is on it.
- [x] 7.2 Add the skill `.claude/skills/review-case-build`, which only the user can start. Verify by running it once on the small gun, after asking the user, and handling what it finds.

- [x] 7.3 Close the gaps its first run found in the checks. Verify by a planted fault for each:
  - a part left on the bench, and a group nobody made;
  - glue too early, too late to test, or left out; a test left out or made too early; a wire soldered before it is laid in;
  - a wire shorter than its way through the gun, or under the closing half;
  - a wire on the wrong pin or on none, two different ones on one pin, a switch turned round;
  - a ground wire left out, a weak charger, a thin cable, two supplies at once;
  - a floor one layer thick, a hole or a thin place in the small gun's outside.
- [x] 7.4 Correct what it found in the small gun's instructions. Verify that `test_docs` compares them, and that `check --small` runs the checks of its shape too.

## 8. Integration

- [x] 8.1 Run the full case suite, ruff and `openspec validate add-case-buildability-checks --strict`. Verify that all pass and that no exported part's shape has changed.

## Workflow follow-up

- A separate change fixes the listed faults of the modular gun, keeping its screws, and empties the list.
