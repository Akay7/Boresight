# Design

## Context

See proposal.md for why. What shapes the approach:

- Three things read the READMEs by path or heading: the site
  (`website/hooks.py`, a fixed map of four files), tests
  (`test_gun_buttons`, `test_server_settings`, `test_website`, the case's
  `test_docs` and `test_small`), and programs that send the user to a section
  by its title (`inject.py`, the case's parts list).
- About 50 comments in the code say "README's 'Sizing'" and similar.
- Today all 57 relative links in the documents work, but most cross-references
  are section titles in quotes, which nothing checks.
- mkdocs is 1.6.1. Its `--strict` fails on a missing file, but only reports a
  missing section unless `validation.anchors` is `warn`.
- Everything earlier is merged into `main`, and this work is on a branch of its
  own from there.

## Goals / Non-Goals

**Goals:**
- A reader gets from the front page to the right guide in one click.
- Nothing measured or learned is lost: every section has a destination below.

**Non-Goals:**
- Reorganising `src/boresight/`, or moving `firmware/`, `hardware/`,
  `deploy/`, `native/`, `experiments/` or `tests/`. Their names say what they
  hold once one table explains them, and CI, services on a Pi and the case's
  tests use the paths.
- Rewriting the Pi, firmware, Vulkan or experiment READMEs. Only their
  references change.
- Redirects for old section links of the main README.
- New features, or fixing the modular gun's faults.

## Decisions

### Guides in `docs/`, component references beside the code

`docs/` is for people using Boresight or wanting to understand it. A
component's README is for people building or changing that component. Plain
Markdown, so it reads the same on GitHub and on the site.

Considered: only shortening the README (the text has no other home), and
writing the guides inside `website/` (unreadable from GitHub's front page).

| File | Holds | From today's README |
| --- | --- | --- |
| `README.md` | What it is, which gun, first shot, guides, folders, trademark note, license | Intro, Why, How it works (short), Hardware, Notes |
| `docs/pc-setup.md` | Install, `/dev/uinput`, start the server, token, firewall, announcement, Windows and macOS | Running the server, Opening the port, Announced, No token, parts of Cursor injection |
| `docs/phone.md` | Zero to first shot with a phone; secure context; USB or Wi-Fi | The phone client |
| `docs/esp32-cam.md` | Quick start, wiring, flashing, setup mode, updates, LED, TLS, resolution | Quick start, The ESP32-CAM client |
| `docs/markers.md` | On-screen or printed; placing, sizing, distance; `markers.toml`; platforms; fullscreen games | Marker system, On-screen markers, Vulkan (short), markers.toml |
| `docs/settings.md` | The settings file, side buttons, display, tuning, zeroing, lens calibration, recording | The settings file to Zeroing, Lens calibration, Saving |
| `docs/how-it-works.md` | Pipeline, accuracy measurements, failure modes, smoothing, hold, shot timing, one shooter, cursor injection | Pipeline, Known failure modes, Marker visibility, Homography, Frame to cursor, Aim smoothing, Cursor injection |
| `docs/protocol.md` | Frame socket, messages, telemetry, every HTTP route | Wire protocol, Dropped frames, Telemetry, Frames and the trigger |
| `docs/status.md` | What is proven, what is not, what may come | Milestones, Future work, every "never yet run" note |
| `docs/development.md` | Setup, tests and fixtures, CI, source map, firmware without a board, the site, releases, OpenSpec | Repo layout, Testing, Synthetic video, Software stack, Without a board |

The Pi gun's guide stays `deploy/pi/README.md`: it is already a full guide,
and its installer and tests refer to it. "The Raspberry Pi gun" and "The
printed case" in the main README become a table row each.

### The case gets three documents

- `hardware/case/README.md`: what can be built today, which gun to choose, the
  commands, printing, both clearances.
- `hardware/case/small-gun.md`: the small gun, with its own checklist items.
- `hardware/case/modular-gun.md`: opens with the warning, then modules,
  building, trigger, kits, power, hub, feedback, skins and its checklist.

The case's tests look sections up by title. Their helper will search the three
files and fail if a title appears in more than one, so the assertions stay as
they are. `REVIEW.md` and the review skill name the gun's guide and the parts
list as what a builder may read.

### What is out of date is dropped, and status has one page

Claims known to be wrong, found while planning:

| The README says | In fact |
| --- | --- |
| "The trigger is not wired yet"; on-screen trigger unticked | It works, held and by tap |
| "There's no camera or video source yet"; the solver "not yet wired" | The server and the Pi gun both feed it |
| Telemetry: "no filtering and no dropout decay" | Both exist, described three sections earlier |
| "No latency figure has been measured"; "no frame rate has been measured on a board" | ESP32-CAM: 12.5 fps, 140-220 ms round trip |
| ESP32-CAM has "4 MB PSRAM" | The board tested has 2 MB |
| Production language C++20 | There is none; the package is Python |
| Binds to loopback "for now", to be changed for the phone | `--host`, token and TLS exist |

`docs/status.md` is a table: part, state (used on real hardware, tested only
in software, not built), what it was checked on and when. A state of "used"
needs a record: a ticked hardware task, a commit, or the user's word.

### Writing rules

- Steps first, reasons after or in `how-it-works.md`. Numbers stay with what
  they were measured on.
- Cross-references are links, never a title in quotes.
- No emulator is named. The docs say what any emulator needs: it reads the
  mouse as a light gun, and runs windowed or borderless.
- System packages are listed for the user to install.
- Headings that are linked to use plain words, so GitHub and mkdocs make the
  same anchor.

### Checks

A new `tests/test_documentation.py` covers every tracked Markdown file except
`openspec/` and the agent skills:

- each relative link's file and anchor exists;
- `README.md` has at most 200 lines;
- each `docs/*.md` is in the site's page map and navigation;
- each `--option` in a shown `boresight`, `boresight-overlay`,
  `boresight-gun` or `boresight.pipeline` command is in that program's
  `--help`. Comparing with the help text needs no change to the programs;
- each document and section that `src/` names in a message exists.

The existing tests that load the README's settings and messages move to
`docs/settings.md` and `docs/protocol.md`. `mkdocs.yml` gets
`validation: anchors: warn`.

Code comments name the document (`docs/markers.md, "Sizing"`), by title.

### The site

`PAGES` in `website/hooks.py` gains the guides and the case's two. All pages
stay at the top level, since links are rewritten to bare page names. `index`,
`firmware`, `case`, `pi-gun` and `flash/` keep their names. Navigation: Start,
Build a gun, Set up and play, Understand, Develop.

`website/docs/` becomes `website/generated/`, ignored the same way.
`tools/vendor-esp-web-tools.sh` moves to `website/`; it finds the repository
from its own folder, which works from there too.

## Risks / Trade-offs

- [A detail is lost in the rewrite] → Group 6 goes through the old README
  heading by heading against the table above, and lists what was dropped.
- [Conflicts with the five open changes] → All finished work was merged
  first. Their remaining tasks are hardware checks that record results;
  `docs/status.md` and the gun's guide take them.
- [Old links to README sections break] → Accepted. The README links every
  guide, and page addresses on the site stay.
- [A stale local `website/docs/`] → It holds only generated files and is
  ignored. Delete it after checking that.
- [The option check misreads a command] → It reads only code blocks and only
  these programs' names.

## What was dropped

Left out of the new documents on purpose, besides the wrong claims above. All
of it is in git history.

| Dropped from the README | Why |
| --- | --- |
| Milestones and the software stack plan, with C++20 | Replaced by `docs/status.md`; the plan was not followed |
| Speed estimates with no source | Measured figures are kept instead |
| The HID descriptor note | An idea that was not built |
| `_NET_WORKAREA`, Qt and Win32 internals of the overlay | Explained in the code; the guide keeps what the user sees |
| A description of each test file | The files say it themselves; the guide gives the groups and how to run them |
| Moving a board that was set up through `menuconfig` | Only concerned boards flashed before setup mode |

The case's text is kept whole, in three files.

## Open Questions

None. The phone path has been used on a real phone: task 6.4 of
`2026-09-12-add-screen-marker-overlay` is ticked. `docs/status.md` says "used in
part", as no measurement was recorded.
