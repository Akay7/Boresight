# Development

For anyone who changes Boresight. To use it, start at
[the front page](../README.md).

## Set up

    uv sync
    uv run pre-commit install

The second command makes git check each commit: lint, format, file hygiene,
and the test suite when a Python file changed. To run the same by hand:

    uv run pre-commit run --all-files

The Python package supports 3.12 and later, and is developed on 3.14. The
fixtures are in Git LFS.

Installed as a package, `pip install .` gives the aiming code alone, which needs
only OpenCV and NumPy, and `pip install '.[server]'` adds the server.

## Separate projects

Each of these has its own environment, lock file and tests, so that the main
package stays small. Run their commands from their own folder:

| Folder | Why it is separate |
| --- | --- |
| `hardware/case/` | Needs a CAD kernel |
| `experiments/hand/` | Needs machine-learning models |
| `experiments/balls/` | Builds on the hand experiment |
| `native/vulkan_overlay/` | C, built with CMake |
| `firmware/boresight-cam/` | C, built with ESP-IDF |

## Tests

    uv run pytest

The suite uses no camera, phone, network or real cursor. Parts that need
hardware run against stand-ins.

Aim is tested with more and more realistic pictures: computed points, drawn
tags, one degraded photo, and frames rendered with Blender. There are two
groups. With **all tags in view** the tests demand accuracy. With **some in
view** they demand it where the geometry allows it, and elsewhere that the
answer is marked as extrapolated.

One thing to know before trusting the first group: with all tags in view,
reversing every tag's corners costs only 1.77 mm and passes. The tests with few
tags catch that.

### Fixtures

| Folder in `tests/fixtures/` | What it is |
| --- | --- |
| `synthetic_photo.png` | One drawn picture with uneven light, blur and noise |
| `synthetic_video/` | 20 rendered frames, all tags in view |
| `close_range/` | 7 rendered frames up close, with 0 to 3 tags in view |
| `esp32cam_video/` | 20 rendered frames as the ESP32-CAM sees them |

They are files and not made anew, so a change in the result is a change in the
code. Each Blender scene is beside its frames. Where the camera aims is taken
from Blender's camera itself, so the tests do not check the solver against its
own arithmetic. The scenes are lit, with a bright screen beside dim paper, by
Cycles, which renders the same picture each time.

They leave out lens distortion, a rolling shutter, motion blur, the depth of
the screen's frame, and screen content that looks like tags. No result here
says anything about those.

To make them again, only for a deliberate change. The last two need Blender;
`BORESIGHT_BLENDER` names it:

    uv run python tests/generate_synthetic_photo_fixture.py
    uv run python -m tests.generate_synthetic_video_fixture
    uv run python -m tests.generate_close_range_fixture

To see the effect of a change in detection, in accuracy and in time:

    uv run python tests/measure_detection.py
    uv run python tests/measure_detection_speed.py

And to replay frames without moving the cursor:

    uv run python -m boresight.pipeline tests/fixtures/synthetic_video --dry-run

A change that helps one situation often spoils another. A
[recording](settings.md#save-what-just-happened) of fast swings, close range,
steep angles, hidden tags and a dark room turns "it feels worse" into a number.

### The firmware without a board

With only Docker installed, or Podman with `CONTAINER=podman` set:

    firmware/boresight-cam/tools/idf.sh emulator build
    firmware/boresight-cam/tools/run-emulator.sh

This runs the real firmware in QEMU, with rendered frames for the camera, a
wired network for the Wi-Fi, and typed commands for the buttons. A suite, off
by default, runs it against the real server:

    BORESIGHT_EMULATOR_TESTS=1 uv run pytest tests/test_firmware_emulator.py

It says nothing about the sensor, the radio, the LED or timing. More in
[the firmware's README](../firmware/boresight-cam/README.md).

### CI

| Workflow | What it does |
| --- | --- |
| `ci.yml` | Lint, format and tests on Python 3.12 and 3.14; the tests that fit there on Windows and macOS; the Vulkan layer, also with sanitizers; the firmware's host tests; the case's checks and files; the Pi gun with only its core dependencies |
| `firmware.yml` | Builds the ESP32-CAM image. For a `v*` tag, publishes a release |
| `site.yml` | Builds the site, and publishes it from `main` |

## Where things are in the code

One picture's way through the server: `stream.py` receives it, `pipeline.py`
takes it through `detect.py`, `marker_map.py`, `lens.py` and `solve.py`,
`aim_hold.py` and `one_euro.py` steady it, `shooter.py` decides whose aim
counts, and `inject.py` moves the cursor.

Everything the package needs while it runs is inside `src/boresight/`, as only
that is installed.

| In `src/boresight/` | What it does |
| --- | --- |
| `server.py` | The web server: addresses, the frame socket, starting up |
| `stream.py` | Reading frames, keeping the newest, counting, listing guns |
| `netaccess.py`, `discovery.py`, `terminal_qr.py` | Token and certificate; the announcement; the QR code |
| `settings.py`, `settings_routes.py` | The settings file and its rules; changing it over HTTP |
| `detect.py` | Finding tags and refining their corners |
| `marker_map.py`, `layout_source.py`, `marker_source.py` | The layout file; printed or on-screen; switching while running |
| `markers.py` | The sheet to print |
| `solve.py` | From corners to the aim, and how sure it is |
| `pipeline.py` | One frame in, one aim out. Also replays recordings |
| `one_euro.py`, `aim_hold.py` | Smoothing; holding through a short loss |
| `lens.py`, `calibration.py`, `zeroing.py` | Lens models; measuring one; zeroing |
| `shot.py`, `shooter.py`, `buttons.py`, `keys.py` | Where a shot lands; whose aim counts; side buttons; key names |
| `inject.py`, `inject_win32.py`, `inject_darwin.py` | The cursor on Linux, Windows and macOS |
| `displays.py` | Which monitors there are |
| `recording.py` | The last seconds, kept to be saved |
| `config/markers.toml` | The reference layout |
| `web/` | The phone's page. What it asks of the camera is in `CONFIG`, at the top of `capture.js` |

| In `src/boresight/overlay/` | What it does |
| --- | --- |
| `layout.py`, `render.py` | Where the tags go; painting them |
| `backend.py`, `qt_backend.py` | What this desktop allows; the window |
| `vulkan_backend.py`, `canvas_format.py` | Starting a game with the Vulkan layer; the file they share |

| In `src/boresight/gun/`, the Pi gun | What it does |
| --- | --- |
| `app.py`, `config.py`, `timing.py` | The main loop; its settings file; when a frame was taken |
| `cameras.py`, `hardware.py`, `pins.py`, `led.py` | Cameras; the Pi's own parts; pin rules; LED patterns |
| `hid.py`, `local.py`, `autostart.py` | Being a USB mouse; aiming at its own screen; starting at login |
| `fakes.py`, `standin_overlay.py` | Stand-ins for `--emulate` and tests |

## The site

The site is made from these guides and the READMEs, which stay the only source.
To see it at `http://127.0.0.1:8000/Boresight/`, rebuilt as you edit:

    uv run --group docs mkdocs serve

A new guide goes into `PAGES` in `website/hooks.py` and into the navigation in
`mkdocs.yml`. The tests say so if you forget, and they fail on a link or a
section that does not exist. `website/generated/` is made by the build: never
edit it.

Keep a link on one line, and out of text indented by four spaces. The site
takes that for code and leaves the link alone.

## Releases

A tag `v1.2.3` builds and publishes the firmware, and the site's flashing page
then offers it. The tag has to match `PROJECT_VER` in
`firmware/boresight-cam/CMakeLists.txt`.

## Planned work

Changes are planned with [OpenSpec](https://github.com/Fission-AI/OpenSpec):
`openspec/specs/` says what each part has to do, `openspec/changes/` holds the
work in progress, and its `archive/` the reasons behind what was done. Small
fixes need no plan.
