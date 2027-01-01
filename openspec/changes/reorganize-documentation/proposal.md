# Proposal

## Why

A newcomer cannot tell what Boresight is made of, which gun to build, or
what works today. The main README is 2,118 lines. It mixes a quick start,
user guides, a protocol reference, design notes and a project diary, and it
contradicts itself: it says the trigger "is not wired yet" and that there is
"no camera or video source yet", beside sections describing both at work.
The case README puts the one gun that can be built 600 lines down, after the
one that must not be.

## What Changes

- **The main README becomes an entrance** of at most 200 lines: what
  Boresight is, the ways to use it and how far each has been proven, a first
  shot, where each guide is, and what each folder holds.
- **A `docs/` folder holds the guides**, one per subject: setting up the PC,
  the phone, the ESP32-CAM, markers, settings and calibration, how it works,
  the protocol, status, and development. The text comes from today's README,
  rewritten for its reader. Measurements and reasons are kept; what is out of
  date is dropped.
- **The case's README is split** into an overview, a guide for the small gun
  and a guide for the modular gun.
- **One page says what has been proven**, on real hardware or only in tests,
  and replaces the milestones and the "never yet run" notes that disagree.
- **Small layout changes:**
  - `tools/`, which holds one script used only by the site, goes away. The
    script moves into `website/`.
  - The site's generated pages move from `website/docs/` to
    `website/generated/`, so that only one `docs/` is there to edit.
- **The site shows the guides** as pages, grouped by what the reader wants to
  do. Existing page addresses stay. Links to sections of the old main README
  (`#setup-mode` and others) stop working.
- **Checks keep it true:** the tests fail on a link or section that does not
  exist, on a command option the programs do not have, and on a main README
  that grows back.

No program behaves differently. Only the wording of messages that send the
user to the README changes.

## Capabilities

### New Capabilities
- `project-documentation`: what the project's documentation tells a reader,
  where each subject lives, and how it is kept true.

### Modified Capabilities
- `project-site`: its pages are the main README, the guides and the component
  READMEs, no longer four READMEs. A link to a missing section also stops the
  build.
- `case-buildability`: the build steps, the wiring and what can be built today
  are given by the case's guides, not by one README.

## Impact

- **Docs:** `README.md`, new `docs/`, `hardware/case/` (README, two new
  guides, REVIEW), and the references in `deploy/pi/`,
  `firmware/boresight-cam/`, `experiments/` and the case review skill.
- **Site:** `mkdocs.yml`, `website/hooks.py`, `website/flash/index.html`, the
  moved script, `.gitignore`, and comments in the site workflow.
- **Code:** text only: the `/dev/uinput` message in `inject.py`, two notes in
  the case's parts list, and comments that name README sections.
- **Tests:** `test_gun_buttons`, `test_server_settings`, `test_website` and
  the case's `test_docs` and `test_small` read the new files. One new test
  checks the documentation.
- **Changes in progress:** five are open. Their remaining tasks say "record
  it in the README", which this change gives a new place.
