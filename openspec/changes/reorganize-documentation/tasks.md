# Tasks

Work on a branch from `main`, after everything earlier is merged. Keep
a copy of today's README to compare against: `git show <start>:README.md`.

## 1. Layout and checks

- [x] 1.1 Move `tools/vendor-esp-web-tools.sh` to `website/` with `git mv`, and update `website/hooks.py`, `.gitignore`, its own usage text and the comment in `tests/test_website.py`. Verify `tests/test_website.py` passes, `tools/` is gone, and `git grep tools/vendor` finds nothing outside `openspec/`.
- [x] 1.2 Move the site's generated pages to `website/generated/`: `mkdocs.yml`, `website/hooks.py` and the folder's tracked `.gitignore`. Check that the old local `website/docs/` holds only generated files, then delete it. Verify a strict site build passes and `git status` shows no generated file.
- [x] 1.3 Set `validation: anchors: warn` in `mkdocs.yml`. Verify that a strict build passes, and that it fails on a link to a missing section added for the check and then removed.
- [x] 1.4 Add `tests/test_documentation.py` with the link and section check over every tracked Markdown file except `openspec/` and the skills. Verify it passes today, and that a planted bad file link and a planted bad anchor each fail, naming the document and the link.
- [x] 1.5 Add the option check: each `--option` in a shown `boresight`, `boresight-overlay`, `boresight-gun` or `boresight.pipeline` command is in that program's `--help`. Verify it passes today and fails on a planted option.

## 2. Guides for using it

- [x] 2.1 Write `docs/pc-setup.md` (install, `/dev/uinput`, starting the server, token, firewall, announcement, Windows and macOS). Verify each command runs as written, or is marked as needing root.
- [x] 2.2 Write `docs/phone.md`: numbered steps to a first shot over USB and over Wi-Fi, what success looks like, usual failures. Verify the steps up to opening the page against a running server.
- [x] 2.3 Write `docs/esp32-cam.md` from the quick start and the client sections, with both wiring pictures and the LED table once. Verify pins, LED patterns and setup-mode times against the firmware source.
- [x] 2.4 Write `docs/markers.md`: on-screen or printed first, then placing, sizing, distance, `markers.toml`, platforms and fullscreen games, linking the Vulkan README. Verify its `markers.toml` example loads with `marker_map`.
- [x] 2.5 Write `docs/settings.md`, and point the settings test in `tests/test_server_settings.py` at it. Verify that test passes, and that the tuning defaults and ranges match `settings.py`.
- [x] 2.6 Point `inject.py`'s `/dev/uinput` message at `docs/pc-setup.md`, and add the check that documents and sections named by messages in `src/` exist. Verify it passes, and fails on a wrong title.

## 3. Guides for understanding and changing it

- [x] 3.1 Write `docs/how-it-works.md` with the pipeline, the accuracy and distance measurements, failure modes, smoothing, hold, shot timing, one shooter and cursor injection, without the claims design.md lists as wrong. Verify every table of measurements from the old README is in it or in a guide.
- [x] 3.2 Write `docs/protocol.md` with the frame socket, every message, telemetry and every HTTP route, and point `tests/test_gun_buttons.py` at it. Verify that test passes, and that the routes listed are the ones the app registers.
- [x] 3.3 Write `docs/status.md`. Take each state from a record (ticked hardware tasks, commits). Verify each "used on real hardware" row names what it ran on and when.
- [x] 3.4 Write `docs/development.md`: setup, tests and fixtures, CI, a source map of every module, firmware without a board, the site, releases, and how OpenSpec is used here. Verify the source map lists every module in `src/boresight/`.

## 4. The case

- [x] 4.1 Split `hardware/case/README.md` into the overview, `small-gun.md` and `modular-gun.md`, each checklist item going with its gun. Make the helper in `test_docs.py` search the three files and refuse a title found twice, and update `test_small.py`. Verify the case's documentation tests pass with their assertions unchanged.
- [x] 4.2 Make `modular-gun.md` open with the warning, and test that the guide of a gun with known faults does. Verify the test fails with the warning removed.
- [x] 4.3 Update the notes in `buildability/plans/small.py` and `small/output.py` that name the main README's sections, `REVIEW.md`, and the review skill. Verify the parts list and `small-gun.md` still give the same steps, and that the full case suite passes.

## 5. The entrance and the site

- [x] 5.1 Rewrite `README.md` in at most 200 lines: what it is, the ways to use it with their needs and state, a first shot, the guides, the folders, the trademark note and the license. Add the length check. Verify that it names every top-level folder in `git ls-files` except hidden ones, by test, and names no emulator.
- [x] 5.2 Update the references in `deploy/pi/README.md`, `firmware/boresight-cam/README.md`, `native/vulkan_overlay/README.md`, `experiments/*/README.md` and `website/flash/index.html` to the guides, as links. Update `test_repository_readmes_point_to_the_case` to where the pins are now given. Verify `git grep -i "main README"` finds no reference to a moved section outside `openspec/`.
- [x] 5.3 Update the comments in `src/`, `tests/` and `markers.toml` that name README sections. Verify that no comment names a main README section that no longer exists.
- [x] 5.4 Add the guides to `website/hooks.py`, and to the navigation and watch list in `mkdocs.yml`, and update the comments there and in `site.yml`. Test that every `docs/*.md` is on the site, and that the page names `index`, `firmware`, `case`, `pi-gun` and `flash/` stay. Verify a strict build passes and that both wiring pictures show.

## 6. Nothing lost

- [x] 6.1 Go through the old README and the old case README heading by heading. Verify each is in a document or in a list of what was dropped and why, and show the user that list.
- [x] 6.2 Run everything together: the main suite, the case suite, `ruff check`, `ruff format --check`, the strict site build and `openspec validate --strict`. Verify all pass.
- [x] 6.3 Read the site as a newcomer with a phone, one with an ESP32-CAM, and one who wants to print a gun. Verify each reaches the right guide from the front page in one click, and that no document contradicts `docs/status.md`.
