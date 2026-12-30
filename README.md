# Boresight

A computer-vision light gun. Printed fiducial markers around the display,
an Android phone or an ESP32-CAM as the barrel camera, absolute mouse
output injected straight into the OS.

The phone just streams video and renders an on-screen trigger button in
a browser tab, over Wi-Fi to a small web server on the PC. All detection
and solving runs on the PC — the phone path needs no firmware, no
wiring, no pairing beyond joining the same network. For a gun that is
its own hardware, an ESP32-CAM inside the shell streams the same frames
over the same socket and wires to the shell's real trigger — see
[The ESP32-CAM client](#the-esp32-cam-client).

Works with NES emulators, MAME, and anything with mouse aim.

## Quick start: the ESP32-CAM gun

From a bare board to the first shot. To use a phone instead, see
[The phone client](#the-phone-client).

**1. Set up the PC**, once. `overlay` draws the markers on the screen, so
there is nothing to print:

    uv sync --extra overlay

Put this in `.boresight/config.toml`, with a token of your own (letters,
digits and `- . _ ~`):

```toml
[server]
host = "0.0.0.0"
token = "choose-your-own"

[view]
marker_source = "screen"
```

On Linux the server also needs access to
[`/dev/uinput`](#running-the-server-current-slice), and port 7331 may need
[opening in the firewall](#opening-the-port-in-the-firewall).

**2. Flash the board**, before soldering anything to it: see
[Configure and flash](#configure-and-flash) for the wiring and the
command. Then take the jumper off IO0 and power the board from 5 V.

**3. Start the server** in your desktop session. Eight tags appear round
the screen:

    uv run boresight

**4. Connect the board to your Wi-Fi.** A new board opens a network of its
own, `Boresight-XXXX`. Join it from a phone, and on the page that opens
pick your Wi-Fi (2.4 GHz only), type its password and the token from step
1, leave the address empty, and tap **Save and restart**. More in
[Setup mode](#setup-mode).

**5. Aim and shoot.** Point the camera at the screen: the red LED turns
solid and the cursor follows. The trigger, or a wire from IO13 to GND, is
the left mouse button; [side buttons](#the-guns-side-buttons) are a right
click or a key, as you set them on the PC. Run games in a borderless
window, as exclusive fullscreen hides the tags.

**If it does not work**, look at the red LED:

| LED | What to do |
| --- | --- |
| Slow blink, for long | It cannot join the Wi-Fi: check the name and password, and that the network has 2.4 GHz |
| Fast blink, for long | It cannot reach the server: check that it runs, the firewall, and that both are on one network. Or enter the PC's address in setup mode |
| Three flashes, pause | A wrong setting, most often the token |
| Brief flash each second | It sees no tags: step back, or turn toward the screen |

**To change or reset the Wi-Fi**, hold the trigger (or join IO13 to GND)
for 5 seconds from power-on, until the LED gives two flashes every 2
seconds, and join `Boresight-XXXX` again. **Save and restart** keeps a
token you leave empty; **Reset to build defaults** erases every setting.
If setup mode does not open, erase the settings, but not the firmware,
through the adapter, wired as for flashing:

    uvx esptool -p /dev/ttyUSB0 --chip esp32 erase-region 0x9000 0x6000

## Why

The original NES Zapper worked by CRT raster timing — the console flashed
a white rectangle and the gun's phototransistor reported whether it saw
the beam. LCDs have no raster, so that method is dead.

Commercial replacements use IR emitters (Wii-style) or a white screen
border (Sinden-style). Boresight uses printed ArUco markers instead:
no wiring, no power supply at the TV, no screen real estate consumed,
and full perspective correction from a single visible tag.

## How it works

1. Markers with known IDs sit at known positions around the bezel.
2. The phone's camera sees some subset of them and streams frames to the PC.
3. Each visible marker contributes 4 point correspondences.
4. Solve a homography from image plane to screen plane.
5. Push the image centre through the inverse — that's the aim point.
6. Filter, then emit as an absolute mouse position.
7. The trigger rides the same connection: pressing it holds the
   primary button down at the aim point, releasing it lets go. A tap is
   a click, and aiming while holding is a drag.

One marker is enough to *compute* a homography — four corner points is
a complete one — but not enough to compute a useful aim point. What
governs accuracy is whether the visible markers enclose the aim point,
not how many of them there are. See
[Marker visibility and accuracy](#marker-visibility-and-accuracy) for
the measured numbers; the short version is that extrapolating from a
single 80mm marker has been measured 2m off on a 1220mm panel, while
any subset that surrounds the aim point stays within ~18mm.

## Hardware

| Part | Notes |
| --- | --- |
| Android phone | Any phone with a modern browser and a rear camera. Doubles as the trigger — no dedicated webcam module or microcontroller needed |
| *or* ESP32-CAM (AI-Thinker) | OV2640 camera, Wi-Fi and 4 MB PSRAM on one small board. Streams to the same server as the phone; see [The ESP32-CAM client](#the-esp32-cam-client) |
| *or* Raspberry Pi Zero 2 W + a CSI camera or USB webcam | A self-contained gun: the Pi aims with its own camera and plugs into the host as a USB mouse, with no server and no Wi-Fi. See [The Raspberry Pi gun](#the-raspberry-pi-gun) |
| USB-serial adapter, 3.3 V logic | ESP32-CAM only. The board has no USB port of its own, so flashing goes through one |
| 5 V supply, at least 1 A | ESP32-CAM only. The camera and radio draw current in bursts, and a weak supply shows up as brown-out resets. The printed case's battery drawers and regulator are one |
| Printed case | Not buildable yet, except the small ESP32-CAM gun. Meant as the shell for the ESP32-CAM or the Pi gun: modular and printable, held together by steel bolts, with AA, AAA, 18650 or USB power, one or two barrels or none, an MX-style or lever microswitch trigger, an optional feedback device, and swappable covers. See [The printed case](#the-printed-case) |
| *or* NES Zapper shell | Gut the phototransistor board. With the phone, the trigger microswitch goes unused since the trigger is on-screen; with an ESP32-CAM it is wired to GPIO13 and becomes the trigger |
| Matte cardstock | Marker substrate. Never glossy |

Phone cameras auto-expose aggressively and hit the same dynamic-range
problem as any other sensor here — pin exposure via the browser's
`MediaTrackConstraints` where the device/browser exposes that control.

### Dedicated hardware

Camera and trigger don't have to be a phone. The ESP32-CAM path is
built — see [The ESP32-CAM client](#the-esp32-cam-client) — and so is a
Raspberry Pi Zero 2 W that does the aiming itself and reports as a USB
mouse — see [The Raspberry Pi gun](#the-raspberry-pi-gun); the ESP32-S3
native-USB path is still [Future work](#future-work). Rolling shutter is workable at short exposure; a global-shutter camera
module trades cost for less motion blur if the stock OV2640 isn't
enough.

## Marker system

Dictionary: `DICT_4X4_50`. Fewest bits per cell means largest cells for a
given paper size, which is what governs detection range. AprilTag 36h11
detects more reliably but needs a physically larger tag for equal range.

Layout: 8 tags minimum — 4 corners plus 4 edge midpoints. Midpoints matter
because a narrow-FOV camera at close range will not see the corners.
Consider a second inner ring for very close play on large displays.

Each position gets a distinct ID, which is what lets the solver identify
a partial view: it knows *which* markers it is looking at, not merely
how many.

### Attaching them

Two mistakes here are silent, so the printable sheet at `GET /markers`
carries the answers on the page — a diagram of which ID goes where, a
position label under every tag, and a `▲ TOP` mark above it.

**IDs are positions, not decoration.** `markers.toml` maps each ID to a
physical location. Swap two tags without changing the file and the
solver receives a permuted but perfectly self-consistent set of
correspondences, fits a homography to it happily, and aims somewhere
else. Nothing reports an error.

**Attach them upright.** ArUco reads a tag's rotation from its own bit
pattern, so a tag stuck on sideways is still *recognised* — but the
detector then reports its corners starting from a physical corner you
did not intend, and they pair with the wrong screen coordinates. Cost
measured by mutation: permuting every marker's corners costs 1.77mm
with all eight in view, because RANSAC averages it away across 32
correspondences, but approaches a full marker's width when only one or
two are visible. **The fewer tags you rely on, the more orientation
matters.**

The default reference layout:

           0 ──── 4 ──── 1
           │              │
           7    screen    5
           │              │
           3 ──── 6 ──── 2

Corners 0–3 clockwise from top-left, then midpoints 4–7 clockwise from
top. Nothing in the code requires this particular assignment — the
config file is the source of truth, and the sheet's labels are derived
from it, so a layout of your own relabels the printout automatically.

The sheet prints two tags to an A4 page, after a page of instructions:
five pages for the default eight 80mm tags. A tag too tall to share a
page (over about 88mm) prints on its own page. Cut on the dashed line,
outside the labels, not around the tag. The white border round each
tag is exactly one cell of its grid wide (13.3mm at 80mm). That is the
quiet zone the detector needs to find the tag's edge at all, so keep it
white and uncovered.

### Sizing

Decode needs roughly 3 px per cell. A 4x4 ArUco is a 6x6 grid including
its black border, so ~20 px across the tag, minimum.

| Distance | FOV | Resolution | Min tag size |
| --- | --- | --- | --- |
| 3 m | 60 deg | 640x480 | ~110 mm |
| 3 m | 60 deg | 1280x720 | ~55 mm |
| 3 m | 30 deg | 1280x720 | ~28 mm |

Narrower optics buy more than higher resolution. The tradeoff is that a
narrow FOV loses tags at close range — hence the midpoint ring.

Print at 100% scale. Never "fit to page".

### Marker visibility and accuracy

All markers sit on the bezel, outside the active panel. That has a
consequence worth knowing before building the mount: **there is a
minimum working distance**, and below it the system cannot work at all.
Rendering the reference scene (1220x686mm panel, 80mm tags, 45 deg FOV,
1280x720, the fixtures' blur, noise and JPEG) from a range of distances
while aiming at screen centre, with sub-pixel corner refinement:

| Camera distance | Markers detected | Aim error |
| --- | --- | --- |
| 700 / 1000 / 1400 mm | 0 | nothing to solve from |
| 1800 mm | 2 | 0.8 mm |
| 2200 / 2600 / 3000 mm | 8 | 1.0 / 1.2 / 1.3 mm |

Close in, the frustum is narrower than the panel, so every bezel marker
falls outside it. No solver change fixes this — it is the case README's
"second inner ring for very close play" note is for.

When only *some* markers are visible, accuracy is governed by their
geometry relative to the aim point, not by their count. Sweeping every
marker subset across every frame of the rendered video fixture (20
frames, all 8 markers in each: 5100 combinations):

| Correspondences used | Aim error |
| --- | --- |
| all 8 markers | 1.4 mm median, 1.5 mm max |
| 4 corners (half the layout) | 1.4 mm median, 1.5 mm max |
| 2 markers, opposite sides | 2.3 mm median, 6.1 mm max |
| 2 markers, same edge | 7.9 mm median, 24.2 mm max |
| 1 marker | 13.5 mm median, up to 132 mm |

Two markers on opposite sides beat two markers sharing an edge by ~3-4x,
and one marker alone is worse again by an order of magnitude at its
worst. (Before sub-pixel corner refinement, the same sweep gave 17.5 mm
median and 488 mm max for a shared edge, and up to 1017 mm for one
marker: refinement shrinks the corner error that extrapolation
amplifies, but cannot remove the amplification.) The reason is
extrapolation: the homography is fitted from the marker
corners, and pushing the image centre through it is interpolation only
while the aim point lies inside those corners. Outside them, sub-pixel
corner error is amplified without bound — and one 80mm marker spans
80mm of a screen that is 1220mm across.

So `solve.py` reports the conditioning of each solve: whether the aim
point falls inside the convex hull of the correspondences, how far
outside it is in mm, and their extent. Across all 5100 combinations,
every solve whose aim point was *inside* the hull landed within 3.0mm,
while flagged solves ranged up to 132mm. Being flagged does not mean
the answer is wrong — close-range frames with one visible marker still
land within a few mm, because a nearer marker occupies more pixels and
localises better — it means the answer is unguaranteed.

**Do not use reprojection error as a validity check.** A single marker
gives four points and eight degrees of freedom, so it fits *exactly*:
reprojection error is ~0.000px precisely when the aim point is least
trustworthy, and the all-markers solve has the highest reprojection
error and the best accuracy. It is anti-correlated with accuracy in the
case that matters.

The real fix for sparse visibility is pose estimation from a marker of
known physical size (`solvePnP`) rather than homography extrapolation,
which turns four coplanar points into a metric pose. It needs camera
intrinsics, which [lens calibration](#lens-calibration) now measures;
the pose step itself is still to do.

## Pipeline

    grayscale
      -> adaptive threshold
      -> contours
      -> quad approximation
      -> perspective unwarp to canonical square
      -> Otsu
      -> bit extraction
      -> dictionary match, 4 rotations, Hamming tolerance
      -> cornerSubPix refinement
      -> undistortPoints (intrinsics from one-time calibration)
      -> findHomography, RANSAC, all correspondences
      -> invert, map image centre to screen space
      -> 1-euro filter
      -> emit

`cv::aruco::ArucoDetector` covers detection through dictionary match.

Two steps that are easy to skip and shouldn't be:

**cornerSubPix.** Integer-precision corners produce a cursor that
vibrates 15-20 screen pixels at rest. Subpixel refinement takes it to 2-3.

**undistortPoints, not undistort.** Cheap wide lenses have real barrel
distortion, but only ~32 corner coordinates matter. Undistorting those is
microseconds; undistorting 300k pixels per frame is not.

## Known failure modes

**Exposure.** The dominant problem. Paper next to a bright screen in a dim
room is a severe dynamic range case — auto-exposure chases the screen and
the tags underexpose to mud. Lock exposure manually and low. Keep some
ambient light on the bezel. Matte substrate only; gloss catches screen
glare and blows out a quadrant of the tag.

**Motion blur.** Shutter speed matters more than framerate. Fast swings
smear the quads until contour detection fails. Short exposure needs light,
which fights the exposure fix above.

**Dropout.** Detection will fail for a few frames mid-swing. Never let the
cursor jump — hold the last good pose and decay. Gyro integration (future
hardware path) covers gaps of ~100 ms cleanly where available. Vision
always remains the authority; an IMU only fills gaps.

**Network.** Wi-Fi adds latency and occasional frame loss a wired camera
didn't have, plus the browser's own capture/encode overhead. Measure
round-trip time before tuning anything else — a dedicated 5 GHz link (or
tethering the phone to the PC as a USB network device) is the first fix
if jitter is unacceptable.

## Software stack

| Layer | Choice |
| --- | --- |
| Detection | OpenCV 4.7+, `objdetect` module (ArUco moved out of contrib in 4.7) |
| Prototype language | Python 3.12+ (developed on 3.14) + numpy |
| Production language | C++20, CMake, vcpkg |
| Package manager | `uv` |
| Web server | FastAPI (Python); serves the phone client and the video/trigger RPC endpoint |
| Phone client | Static HTML/JS page: `getUserMedia` capture + on-screen trigger button, no native app |
| Transport | WebSocket (or WebRTC if `getUserMedia`-over-WebSocket latency proves too high) |
| Filtering | 1-euro filter, hand-rolled (~30 lines) |
| Marker generation | `generateImageMarker` -> SVG -> PDF |
| Calibration | `calibrateCamera`, chessboard target |
| Firmware | None required for the phone path. The ESP32-CAM client, a Wi-Fi camera mirroring the phone architecture, is `firmware/boresight-cam/` (ESP-IDF v5.x, C). Still future and independently optional: a wired native-USB HID trigger needs an ESP32-S3 (TinyUSB) — the plain ESP32 in ESP32-CAM has no native USB. A camera-equipped ESP32-S3 board (e.g. XIAO ESP32S3 Sense) does both on one chip |
| Config | TOML |
| Testing | `pytest` |
| Code quality | `ruff` (lint + format), `pytest` and `pre-commit`, enforced at commit time and in GitHub Actions CI |

Detection runs ~3-6 ms at 640x480 in C++. Python adds 1-2 ms of overhead,
which is acceptable for v1. Network hop time is on top of that and is the
new dominant latency term versus the old wired-webcam path.

Pin exposure manually wherever the platform allows it — browser
`MediaTrackConstraints` on the phone path, `CAP_PROP_AUTO_EXPOSURE` on the
future wired path. This single setting determines whether the project
works, on either path.

## Cursor injection

**Trigger.** The phone's page renders a trigger button. Pressing it sends
`{"type": "trigger", "state": "down"}` over the same WebSocket connection
the video arrives on, and releasing it sends `"up"`. The PC-side handler
holds the button down (the virtual pen's tip) at the current aim point
until the release, so frames in between drag. A plain `{"type":
"trigger"}` with no `state` is still a single click. The button can
never stay stuck down: the server lets go when the holding session ends,
and when it sends nothing at all for 2 seconds. No separate USB HID
device is needed for v1.

The `down` also carries `frame_ms`: the timestamp of the latest frame the
phone sent. The cursor on screen is the *smoothed* aim, which trails a
fast swing, so a shot fired "where the cursor is" lands behind where the
player was pointing. Instead the server keeps the last second of each
session's unsmoothed aim points by frame timestamp (`shot.py`), waits
until the named frame has been processed (tens of milliseconds, at most
250 ms), moves the cursor to that frame's raw aim point, presses there,
and lets smoothing carry on from the next frame. If that frame (and
anything within 100 ms of it) did not solve, the shot fires where the
cursor is, as does any trigger without `frame_ms` — older clients are
unaffected. Trigger messages keep their order, so a quick tap whose
`down` is still waiting for its frame is still a press, then a release.

Two paths for the aim coordinate, selectable by config flag.

**Direct injection.** Chosen by platform: a uinput virtual absolute
pointer on Linux, `SendInput` with `MOUSEEVENTF_ABSOLUTE |
MOUSEEVENTF_VIRTUALDESK` on Windows (`inject_win32.py`), and Quartz
`CGEvent`s on macOS (`inject_darwin.py`), both over plain `ctypes`.
The Windows and macOS backends are unit-tested against fakes but not
yet run on real hardware. The cursor maps onto the primary display
unless you [choose another](#choosing-the-display). macOS needs the Accessibility permission
for the terminal (or Python) that starts the server; without it the
server refuses to start and says where to grant it. Zero added latency,
works with emulators. Some fullscreen-exclusive titles ignore synthetic events —
confirmed on one real title (Blue Estate) that switches its own input
handling to raw/relative mouse capture specifically in fullscreen,
ignoring the OS cursor entirely; its own "Light Gun Mode" setting
turned out to be the actual fix, not anything on Boresight's side.

On Linux the virtual pointer is a pen hovering over a display tablet,
so it can move the cursor without clicking. It hovers only while
something aims: it comes into proximity with the first aimed frame and
leaves once [the dropout hold](#holding-through-a-brief-dropout) runs
out or the aiming camera disconnects. A trigger pulled while nothing
aims clicks nowhere. Your own mouse is a separate pointer and works
normally whenever the pen is away. Left hovering at a stale aim, the
pen kept the window under it (VS Code, seen on KDE Plasma) from taking
the mouse's clicks until the window was hidden and shown again.

For a title where no such in-game setting exists, every backend can
also emit a relative delta alongside its normal absolute placement —
**off by default, and not safe to enable casually.** Continuous
relative deltas computed from a noisy tracked position accumulate
error with no correction the way absolute placement has, and drift
into a screen corner given enough time; confirmed exactly that way in
practice. `rel_scale` (device-motion units per full screen sweep; see
[Tuning](#tuning-less-lag-or-less-jitter)) enables it if set to
anything nonzero — treat this as a supervised experiment for one
specific title, not a setting to leave on.

**Hardware round-trip (future).** PC computes the coordinate, sends it
over serial to an ESP32-S3 (native USB), which emits the absolute HID
report. Costs 2-4 ms, but the OS sees a genuine USB pointing device that
nothing can distinguish from real hardware. Not needed for the
phone-based v1; see [Future work](#future-work).

Build direct first. The homography code is agnostic to the consumer.

HID descriptor note: X and Y must use `Input (Data, Var, Abs)` with
logical min 0, max 32767, 16-bit fields. The Abs flag is the entire
difference between a pointer that jumps to where you aim and one that
nudges from wherever the cursor happens to be.

## Running the server (current slice)

The server does three things: serves the phone client, receives its
camera frames over a WebSocket and drives them through the pipeline to
the OS cursor, and exposes `POST /cursor/move` (normalized
`{"x": 0.0-1.0, "y": 0.0-1.0}`) plus the printable marker sheets. The
trigger is not wired yet — see Milestones.

**Setup**

    uv sync
    uv run pre-commit install

The second command is one-time per clone: it wires up `ruff` (lint +
format), a few hygiene checks and the test suite (`uv run pytest -q`,
about 12 seconds, only when a Python file is staged) as a git commit
hook, so violations are caught before they land instead of drifting in
silently. Run the same checks on demand with:

    uv run pre-commit run --all-files

CI (`.github/workflows/ci.yml`) runs lint, format and the suite on
Python 3.12 and 3.14, builds and tests the Vulkan layer natively and
under ASan+UBSan, and runs the ESP32-CAM firmware's host tests. The
QEMU emulator tests stay opt-in and are not run there.

**`/dev/uinput` permission.** The server needs read/write access to
`/dev/uinput`, which is root-only by default on most distros. Grant it
via udev instead of running the server as root:

    # /etc/udev/rules.d/60-uinput.rules
    KERNEL=="uinput", GROUP="input", MODE="0660"

then add your user to the `input` group (`sudo usermod -aG input $USER`,
then re-login) and reload udev rules
(`sudo udevadm control --reload-rules && sudo udevadm trigger`).

**Run**

    uv run boresight

`boresight` is the console script `uv sync` installs; `uv run python -m
boresight.server` is the same program and takes the same flags, as
`boresight-overlay` and `python -m boresight.overlay` are for the
on-screen markers. Binds to `127.0.0.1:7331` only — fine for now since the only client is
`curl` on the same machine. This will need to change once the phone is
actually in the loop: a phone on Wi-Fi is a separate device and can't
reach loopback at all. Serving one means binding an address the LAN can
route to — see "The phone client" below, which is also where the token
comes in. Move the cursor to screen center:

    curl -X POST http://127.0.0.1:7331/cursor/move \
      -H 'Content-Type: application/json' \
      -d '{"x": 0.5, "y": 0.5}'

**Test**

    uv run pytest

The suite runs entirely against a fake backend and never touches
`/dev/uinput`. It exercises the WebSocket path too, by replaying the
checked-in fixtures through it — Starlette's test client drives the ASGI
app directly, so no socket is opened and no camera is involved.

## Homography solving (standalone)

`solve.py` implements the Pipeline section's homography step: given
marker correspondences (a known screen-plane position in mm paired with
a detected image-plane position in px), it solves `findHomography`
(RANSAC, all correspondences), inverts it, and maps the image centre
through the inverse to get the screen-space aim point. It takes plain
correspondence data — no config file or detector call of its own — so
it composes with whatever produces those correspondences. Alongside the
aim point it reports the solve's conditioning (see
[Marker visibility and accuracy](#marker-visibility-and-accuracy)); it
never refuses on conditioning grounds, because what to do about a
low-confidence aim point — README's hold-last-good-pose-and-decay — is
the consumer's call.

Its tests are organised as two decks, which assert different things:

- **Deck A, full visibility** — the whole layout in frame
  (`test_solve_synthetic_image.py`, `test_solve_e2e_realistic.py`,
  `test_solve_video_e2e.py`). Tight tolerances; this is the statement
  of best-case accuracy.
- **Deck B, partial visibility** — only some markers in frame
  (`test_solve_partial_markers.py`, `test_solve_close_range.py`). Where
  the geometry supports accuracy it asserts accuracy; where it does not
  it asserts the solve is *flagged*, since no solver can recover an
  accurate aim point by extrapolating far outside its own
  correspondences.

There's no camera or video source yet — markers aren't even printed
(see Milestones) — so it's tested entirely with synthetic data, in
increasingly realistic stages: pure synthetic geometry (a known
ground-truth homography generates synthetic correspondences directly,
`tests/test_solve.py`); a synthetic rendered image (ArUco markers drawn
onto a canvas and warped by a known homography, run through the real
detector in `detect.py`, then through `solve.py`,
`tests/test_solve_synthetic_image.py`); and that same rendered image
degraded with the failure modes the "Known failure modes" section below
names as dominant in practice — uneven exposure, blur, sensor noise —
run through the full detect-then-solve pipeline end to end
(`tests/test_solve_e2e_realistic.py`), the closest available
approximation to "solve.py against a real photo" until an actual camera
exists. All three assert the recovered aim point against the known
ground truth within a documented tolerance. Run them with the same
`uv run pytest` as the rest of the suite.

The third stage's photo is checked in, not regenerated per test run —
`tests/fixtures/synthetic_photo.png` plus its ground-truth metadata,
`tests/fixtures/synthetic_photo.json` — so it's a real regression test:
a `detect.py`/`solve.py` change that alters the result against this
exact image is a signal worth investigating, not noise from a
re-rolled random seed. Regenerate it (only for a deliberate change to
the layout or degradation model) with:

    uv run python tests/generate_synthetic_photo_fixture.py

### Synthetic video (per-frame behaviour)

A stateless solver can be right on every frame in isolation and still
produce a trajectory that jitters, because each frame's homography is
fitted independently. `tests/test_solve_video_e2e.py` covers that:
it runs the whole `detect.py` → `solve.py` pipeline over a checked-in
frame sequence and asserts both per-frame accuracy and that
consecutive-frame aim points track the known consecutive-frame camera
motion — no discontinuities the input motion doesn't justify.

The fixture is a Blender render (`tests/fixtures/synthetic_video/`): a
lit, colourful 16:9 panel, markers printed on white cardstock stuck to
the bezel *outside* the active area (hence their negative `markers.toml`
coordinates), and a dim room behind. Frames are JPEG, which is what the
phone will actually stream.

The lighting is real, not painted on. The panel is the only emitter;
the bezel, cardstock and room are Principled BSDF surfaces lit by area
lamps, rendered in Cycles, with a roughness map separating matte
cardstock from the semi-gloss bezel. So the bright-screen / dim-paper
dynamic range case above is an optical consequence — real falloff
across the marker layout, real spill from the screen onto the paper,
real blown highlights — rather than a brightness constant per surface.
Cycles costs ~6s a frame against Eevee's ~0.8s, and earns it twice
over: it actually transports light, and it renders pixel-identical
across runs where Eevee drifted by 1 LSB, which is what lets the
checked-in fixtures regenerate reproducibly.

What the scene still does **not** model, so no result here is evidence
about it: geometric depth (the bezel is painted on a flat plane, so it
never occludes a marker at an oblique angle), lens distortion, rolling
shutter, and panel content detailed enough to produce false-positive
quad candidates for the detector.

Blender buys one thing a warped 2D canvas can't: each frame's
ground-truth aim point is computed from the rendering camera's own pose
— where its optical axis meets the panel plane — with no homography
involved. So the test checks `solve.py` against an independent
reference rather than against its own arithmetic. `scene.blend` is
checked in alongside the frames so the scene can be opened and
inspected rather than only re-derived from a script.

A second fixture, `tests/fixtures/close_range/`, renders the same scene
from close in, where the bezel markers fall outside the frustum. Its
poses were chosen to yield 0, 1, 2 and 3 visible markers, so Deck B
covers "cannot solve at all" through "solvable but extrapolating"
through "partial but still well-conditioned".

Regenerating either needs Blender (`blender-5.2`; override with
`$BORESIGHT_BLENDER`). Running the tests does not — Blender is not a
project dependency:

    uv run python -m tests.generate_synthetic_video_fixture
    uv run python -m tests.generate_close_range_fixture

`detect.py` wraps `cv2.aruco.ArucoDetector` with cornerSubPix
refinement enabled (`CORNER_REFINE_SUBPIX`, window one marker module
wide); undistortPoints is a separate step, applied only once the
camera is calibrated (see [Lens calibration](#lens-calibration)). `uv run python tests/measure_detection.py` prints corner and aim
error per fixture, with and without refinement. Each streaming session
detects through its own `MarkerTracker`: while its markers stay in view
and at least 36px across, it searches a half-size frame and refines
corners at full resolution, falling back to the full search on any miss
and at least every 10 frames (on one core: 1080p 27 → 5 ms, 720p phone
3.3 → 2.1 ms; ESP32-CAM-sized markers always get the full search).
`--full-frame-detection` turns it off; `uv run python
tests/measure_detection_speed.py` measures it. Per-frame behaviour over a synthetic frame sequence is covered
below; what's still missing is a real video source, 1-euro filtering,
and any wiring into `server.py`.

## Frame to cursor

`pipeline.py` is the composition: one frame in, one cursor move out. It
converts to greyscale, runs `detect.py`, looks each detected ID up in
the marker map, pairs its corners into correspondences, calls
`solve.py`, divides the millimetre aim point by the configured screen
size, and hands the normalized result to an `inject.py` backend. It
holds no state between frames.

Replay a recorded sequence through it — this is the whole path, and it
moves the real cursor:

    uv run python -m boresight.pipeline tests/fixtures/synthetic_video

Add `--dry-run` to print the aim track instead:

    frame    1  8 markers  aim (   300.7,    201.0) mm  cursor (0.2465, 0.2930)
    ...
    frame    3  1 markers  aim (    86.2,    342.1) mm  cursor (0.0707, 0.4987) EXTRAPOLATED
    frame    1  0 markers  no emission: no_markers

`solve.py` deliberately decides nothing about a low-confidence aim
point, leaving it to whoever consumes one. `pipeline.py` is that
consumer, so it has to answer four questions, and being stateless
constrains every answer:

| Case | Behaviour |
| --- | --- |
| Nothing to solve from (no markers, or fewer than four correspondences) | Emit nothing, return an outcome. Not an exception — dropout is the steady state, not an error |
| Solve flagged as poorly conditioned | **Emit it**, and report the flag |
| Aim point off the panel | Clamp into `[0, 1]` at the emission boundary, and report that it was clamped |
| Detected ID absent from the map | Ignore it, count it, solve from the rest |

Emitting flagged solves is the one worth arguing about. Flagged does not
mean wrong — the close-range fixture's one- and two-marker poses are
flagged and still land within a few mm — and suppressing them would
blank the cursor in exactly the close-range case the midpoint marker
ring exists to serve. But the same flag also covers the single-marker
extrapolation measured 2m off, which clamps to a screen corner and looks
like a plausible cursor position. Without temporal state there is no
principled way to tell those apart — which was the argument for a
1-euro filter, now added a layer below this one (see "Aim smoothing").

So what's still absent from `pipeline.py` itself, and deliberately: **no
filtering, and no hold-last-good-and-decay on dropout.** An unsolvable
frame simply leaves the cursor where it was rather than inventing a
position. Smoothing lives outside this module on purpose, so it stays
true; see "Aim smoothing" for where it actually lives.

Tests are in two layers. `tests/test_pipeline.py` stubs the detector to
drive each policy branch directly; `tests/test_pipeline_e2e.py` replays
both checked-in fixtures through the real detector into a fake backend
and asserts the emitted track against the manifests' ground truth.

One measured caveat about the full-visibility deck, recorded because it
is the kind of thing that lets a bug ship: with all eight markers in
frame, accuracy is nearly insensitive to how corners are paired.
Reversing the map's corner order to counter-clockwise — reflecting every
marker about its own diagonal — costs just 1.77mm, well inside the 4mm
tolerance, because RANSAC averages a per-marker permutation away across
32 correspondences. The sparse close-range assertions catch it, since
there the permutation is the entire fit. Corner order is pinned exactly
in a unit test; the full-visibility numbers should not be trusted for it.

## Aim smoothing

`one_euro.py` implements a one-euro filter (Casiez et al.) over the
normalized 2D aim position, and `inject.py`'s `SmoothingCursorBackend`
wraps it around a `CursorBackend`: `move_absolute` runs its input
through the filter before forwarding it, `click` passes straight
through. It lives at that seam rather than inside `pipeline.py` on
purpose — `AimPipeline` stays exactly as stateless as the section above
describes. Each streaming session gets its own `SmoothingCursorBackend`
(inside a `SessionPipeline`, from `MarkerSourceController`), so two
cameras are never blended into one filter, and a session keeps the same
filter state across a marker-source switch instead of resetting it every
time the solver is rebuilt.

The tradeoff is the point: a steady aim is smoothed heavily (frame-to-
frame detection noise stops reading as visible dribble), while a fast,
sustained swing to a new target is smoothed much less, so it does not
feel laggy. Both follow from the same speed-adaptive cutoff — see the
module docstring for the formula.

### Timed by the camera, not the network

The filter's notion of time between two frames is the difference of
their capture timestamps — the 8-byte header each frame already carries
(see "Wire protocol") — not when they happened to reach the server. Wi-Fi
and queueing jitter would otherwise become a wrong interval, and the
filter would turn it into aim jitter. The phone stamps a frame when the
camera captured it (`requestVideoFrameCallback` metadata where the
browser has it, otherwise the moment it is drawn from the video, never
after JPEG encoding), and the ESP32-CAM uses the camera driver's frame
timestamp.

`stream.CaptureClock` does the conversion, once per session: client
timestamps are only differenced against the same client's previous
one, never compared with the server's clock or another session's. A
timestamp that cannot be a real frame interval — repeated, backwards,
more than a second after the last one, or not a number — is replaced by
the server's own interval for that one frame (clamped to 1 ms–1 s), so a
misbehaving clock can neither stall the filter nor blow it up.

`POST /cursor/move` is unaffected: the route keeps the raw, unwrapped
backend from `app.state.cursor_backend`, so an explicit requested
coordinate always lands exactly, never smoothed toward wherever
aim-derived movement last left the filter.

### The settings file

Every option lives in `.boresight/config.toml` (another path with
`--config`); a flag given on the command line overrides its key for
that run, and `uv run boresight --help` lists them by table. Everything
is optional:

```toml
[server]
host = "0.0.0.0"        # --host
port = 7331             # --port
token = "..."           # --token; a secret, like the TLS key beside it
token_auto = false      # --token-auto / --no-token-auto
tls = true              # --tls / --no-tls
qr = true               # --qr / --no-qr
announce = true         # --announce / --no-announce: see "Announced on the local network"
# certfile, keyfile     # --certfile, --keyfile

[markers]
layout = "file"         # --markers: file, file:<path>, screen:<W>x<H>

[detection]
tracked = true          # --tracked-detection / --full-frame-detection
coarse_min_side_px = 36 # half-size search only while markers are this big
full_pass_every = 10    # a full search at least this often, in frames
backoff_frames = 10     # full searches after a half-size miss

[recording]
seconds = 10            # --record-seconds; 0 disables
max_mb = 64             # --record-max-mb

[buttons]               # the gun's side buttons; see "The gun's side buttons"
a = "right-click"       # --button-a
b = "none"              # --button-b

[view]
display = "HDMI-A-1"    # --display; see "Choosing the display"

[tuning]                # below; changed live from the phone
```

A bad value, in the file or a flag, stops the server with a message
naming it. The phone saves only `[tuning]` and `[view]`; the other
tables are yours and are kept as written (comments are not). Lens and
zeroing results are measurements rather than settings and live beside
it in `lenses.json` and `zeroing.json`.

### The gun's side buttons

A gun with [side buttons](#wiring) only says which one went down. What it
does is set here, on the PC, so changing it never touches the gun:

```toml
[buttons]
a = "right-click"
b = "r"
```

Each takes one of:

- `right-click`: the right mouse button, where the gun aims;
- a key: `a` to `z`, `0` to `9`, `f1` to `f12`, `space`, `enter`,
  `escape`, `tab`, `backspace`, `insert`, `delete`, `home`, `end`,
  `page-up`, `page-down`, `up`, `down`, `left`, `right`, `left-shift`,
  `right-shift`, `left-ctrl`, `right-ctrl`, `left-alt` or `right-alt`;
- `none`.

Unset, A is `right-click` and B is `none`. Restart the server after a
change. The mouse button or key stays down for as long as the gun's button
is held, and is let go if the gun disconnects or goes silent for 2 seconds.

- **To reload by pointing off the screen, use a key.** On Linux a right
  click, like the trigger, does nothing while no markers are in view. A key
  works wherever the gun points.
- **A key goes to the window with the keyboard focus**, as from a real
  keyboard.
- **Names are positions on a US keyboard.** With another layout the same
  position may type another character. Games mostly read the position.
- **On Wayland, some GTK programs take the right click for a middle
  click**: the cursor is a virtual pen, and they swap a pen's two buttons.

### Choosing the display

On a desk with several monitors, pick the one the gun aims at in the
phone's **Aim tuning** panel, or with `view.display` / `--display`. It
applies to the cursor and the on-screen markers together, takes effect
at once, and is saved with the other settings. Displays go by output
name (`GET /displays` lists them: `HDMI-A-1`, `\\.\DISPLAY2`, a number on
macOS); none chosen means the primary one.

Windows and macOS map the cursor onto that monitor directly. On Linux
the compositor decides where the cursor device lands, so Boresight asks
it to pin the `boresight-cursor` tablet to the output: through KWin on
KDE Plasma (which may save it in `~/.config/kcminputrc`, as System
Settings would) and with `xinput map-to-output` on X11. Other Wayland
desktops (GNOME, sway, …) have no interface for this; map the
`boresight-cursor` tablet in their own tablet settings instead. With no
display chosen, nothing is pinned.

### Tuning: less lag or less jitter

Tuned by feel, not measurement, so the phone's **Aim tuning** panel
changes these live — every streaming session picks a change up on its
next frame, no restart or reconnect — and **Save settings** writes them
to `.boresight/config.toml` (another path with `--config`):

- **`min_cutoff`** (default `0.5` Hz, 0.01–10) — how hard a *held* aim
  is smoothed. Raise it if the cursor visibly creeps into position after
  you stop instead of landing there; too high and a steady aim shakes
  with raw detection noise.
- **`beta`** (default `1.0`, 0–10) — how much a *fast* swing cuts
  through the smoothing. Raise it if a quick swing still feels laggy
  mid-motion.
- **`hold_s`** (default `0.75`, 0–5; 0 is off) — see the next section.
- **`rel_scale`** (default `0`, 0–10000) — see
  [Cursor injection](#cursor-injection); leave it at 0.

Each is resolved at startup as flag > environment variable > file >
default: `--aim-min-cutoff` / `BORESIGHT_AIM_MIN_CUTOFF`, `--aim-beta` /
`BORESIGHT_AIM_BETA`, `--aim-hold-s` / `BORESIGHT_AIM_HOLD_S`,
`--rel-scale` / `BORESIGHT_REL_SCALE`. A value that is not a number in
range stops the server with a message naming it. A value pinned by a
flag or variable is marked on the phone, and saving without changing it
leaves the file's own value alone.

    BORESIGHT_AIM_MIN_CUTOFF=5.0 uv run boresight

The file also keeps the phone's `[view]` choices — marker source,
overlay margin, debug overlay — which otherwise reset on a restart;
saved on-screen markers are started again in the background at startup.
Saving rewrites the file (comments are not kept); every other table is
left as it was. Over HTTP: `GET /settings`, `POST
/settings/tuning` (any subset, range-checked, 422 otherwise) and `POST
/settings/save`, all behind the token like everything else.

### Holding through a brief dropout

`aim_hold.py`'s `HoldingPipeline` wraps an `AimPipeline`: on a frame
that does not solve, if a solved frame landed within the last `hold_s` (0.75s by default), it
re-sends that same position to the (smoothing-wrapped) cursor backend,
so an ordinary short dropout (a marker briefly occluded, motion blur)
does not count as losing the aim. Re-sending an unchanged position
through the one-euro filter converges to that same position regardless
of elapsed time, so holding cannot itself introduce a jump — only fresh
device traffic. Once the window lapses with no new solve, holding stops
and the backend is told nothing is aiming: the Linux pen leaves
proximity and the cursor disappears until the next solve.

The pen used to stay in proximity for good, which libinput (1.32's
tablet proximity-timer plugin) does not allow a pen to do silently: a
pen that has never sent a proximity out of its own is forced out 50 ms
after its last event and back in with the next. At the ESP32-CAM's 12
frames a second, 80 ms apart, the cursor blinked on every frame however
well the aim held. The pen now sends one real proximity out when it
first comes in, which turns that timer off for the device. Each session has its own `HoldingPipeline`,
rebuilt whenever the marker source changes, so a switch does not carry a
held position from the old source into the new one. The wire report and
debug overlay are unaffected either way — a held frame is still
reported exactly as the unsolved frame it is.

### One shooter at a time

There is one cursor and there can be several cameras. One session owns
the cursor at a time (`shooter.py`), and only its aim — solved frames,
dropout holds and shots — moves it:

- pulling the trigger takes the cursor, from anyone;
- otherwise a free cursor goes to the first session whose frame solves,
  so a player already aiming is not interrupted by someone walking into
  view of the markers;
- the owner keeps it for as long as its aim keeps arriving, and loses
  it after 1 second without any (0.75 s of dropout hold plus 1 s, if it
  lost the markers), or at once when it disconnects.

Everyone else's frames are still solved, smoothed by their own filter
and reported back as usual; their moves just stop at the gate, so a
handover jumps to the new owner's own smoothed aim instead of blending
two streams. Each stats message carries `"cursor": "yours" | "other" |
"free"`, which the phone shows as its "Cursor" row and which `GET
/sessions` lists for a device with no screen. The server logs `cursor
now follows <client>` at every handover. The trigger button itself is
still shared: holds from several sessions keep it down together.

### Zeroing the gun

The cursor goes where the *camera* points. A camera mounted 1° off the
barrel is ~3.5 cm off at 2 m, and games hide the cursor, so zero the gun
once: tap **Zero** on the phone, then aim through the sights at each
target and pull the trigger. With on-screen markers the overlay draws
the targets (four corners, then the centre); with printed markers,
shoot the four corners of the picture. Shots during zeroing never click
the game. The last target is optional: take it from a metre closer or
farther and the camera-to-barrel offset (parallax) is fitted too;
otherwise that offset is exact only at the distance you zeroed from.

The correction is a fixed image-space offset for the mount's tilt,
which holds at any distance and angle, rather than a screen-space warp
that is right only where you stood (`zeroing.py`). It is stored per
phone in `.boresight/zeroing.json` and reloaded on connect; **Reset**
forgets it. Re-zero after remounting the phone or changing its camera
resolution.

## The phone client

The phone loads a page in its browser, which captures from the rear
camera and streams frames to the PC. Nothing is installed on the phone.
The page also links to the printable marker sheet (`GET /markers`),
authorized by the same session cookie as the page, so the tags can be reached from whichever
device is in front of a printer without hunting for the URL.

### Read this first: the camera needs a secure context

**A phone loading `http://192.168.1.20:7331` will find no camera API at
all.** Not a denied permission — `navigator.mediaDevices` is simply
absent. Browsers expose capture only in a secure context, and a LAN IP
over plain HTTP is not one. `localhost` is the sole exemption.

This is the first thing that will stop you, and the symptom does not
suggest the cause, so the client detects it and says so on screen.
There are two ways through:

**1. USB, no certificate** — the better path, and the one to measure
with. Plug the phone in and forward the port:

    adb reverse tcp:7331 tcp:7331
    uv run boresight

Then open `http://localhost:7331` on the phone. `localhost` is a secure
context, so there is no certificate, no interstitial, and no Wi-Fi hop
in the latency you are trying to measure.

**2. TLS over Wi-Fi** — how it is actually meant to be played:

    uv run boresight --host 0.0.0.0 --token-auto --tls

which prints the exact URL to open, token included:

    Open this on the phone:  https://192.168.1.20:7331/?token=xK3f...

followed, in an interactive terminal big enough for it, by the same URL
as a QR code to scan with the phone's camera. It is printed, never
logged, and left out when output is redirected; `--no-qr` turns it off
(e.g. while screen-sharing).

The certificate is self-signed, so the phone shows a warning the first
time. It is generated once into `.boresight/` and reused, so accepting
it is a one-time cost rather than a per-restart one.

It is reused only while it still fits, though. At startup the server
checks that the certificate covers the address it is about to print and
is not within 30 days of expiry; if the PC's address changed (a new
DHCP lease, another network) it generates a new one and logs a warning
with the old and new SHA-256 fingerprints. Phones then show the warning
once more, and an ESP32-CAM built with the old certificate needs the new
one copied in and a reflash (see below). The new certificate keeps the
last few addresses it covered, so moving back and forth between known
networks does not replace it again. A `--certfile`/`--keyfile` you
supply is never checked or replaced.

### Opening the port in the firewall

Only for the Wi-Fi path. The USB path above needs no firewall change at
all — `adb reverse` carries the connection over the USB cable and the
server never leaves loopback, which is one more reason to start there.

Most desktop Linux ships with a firewall that drops inbound connections
by default, so the server binds `0.0.0.0` successfully, prints its URL,
and the phone still cannot reach it. The symptom is unhelpful: the
phone's browser just spins and times out, and the server logs nothing,
because the packets never arrive.

Diagnose it before changing anything. On the PC:

    ss -ltnp | grep 7331

If that shows the server listening but the phone times out anyway, it is
the firewall (or the two devices are on different networks — guest Wi-Fi
and AP isolation both do this, and no firewall rule will fix that).

**firewalld** (openSUSE, Fedora, RHEL). The examples below use the
`home` zone, which is the right place for a rule like this: a trusted
home network, not whatever the machine might join later. Confirm your
Wi-Fi interface is in it before adding anything — a rule added to a zone
the interface is not in succeeds, reports success, and changes nothing:

    firewall-cmd --get-active-zones

Try it without persisting first, so a reload or reboot undoes it:

    sudo firewall-cmd --zone=home --add-port=7331/tcp

Once the phone connects, keep it:

    sudo firewall-cmd --zone=home --add-port=7331/tcp --permanent
    sudo firewall-cmd --reload

**ufw** (Ubuntu, Debian). Scope it to your subnet rather than opening the
port to everything:

    sudo ufw allow from 192.168.1.0/24 to any port 7331 proto tcp

Use whatever port you passed to `--port`; 7331 is only the default.

**Scope the rule to your LAN.** What you are exposing is an endpoint
that moves your mouse and clicks it. The token is what stands in front
of it, and a firewall rule limited to the local subnet is the second
layer — worth having, because the token is still printed in a URL you
open on the phone, and a device sends it in its handshake URL. firewalld can be told the same thing precisely:

    sudo firewall-cmd --permanent --zone=home --add-rich-rule='rule family=ipv4 source address=192.168.1.0/24 port port=7331 protocol=tcp accept'

(One line — the rule is a single argument, and a backslash inside the
quotes would land in the rule text rather than continuing the command.)

To close it again afterwards:

    sudo firewall-cmd --zone=home --remove-port=7331/tcp --permanent
    sudo firewall-cmd --reload

### Announced on the local network

Bound to a network address, the server announces itself over multicast
DNS (mDNS / DNS-SD) as a `_boresight._tcp` service, for as long as it
runs. An ESP32-CAM whose server address is left empty finds it that way
before every connection attempt, so the PC's address can change without
reconfiguring the device. The announcement carries the address, the
port, the frame socket path and whether TLS is on — never the token,
since anything on the network can read it. A server bound to loopback
announces nothing.

Check it from the PC (`avahi-browse` is in the `avahi-utils` or
`avahi-tools` package):

    avahi-browse -rt _boresight._tcp

    = wlp194s0 IPv4 Boresight on gaming-pc    _boresight._tcp    local
       hostname = [boresight-gaming-pc.local]
       address = [192.168.1.20]
       port = [7331]
       txt = ["v=1" "tls=0" "path=/ws/frames"]

The device's question arrives as multicast on UDP port 5353, which a
firewall has to let in. firewalld's `home` zone does by default; another
zone needs `sudo firewall-cmd --zone=<zone> --add-service=mdns`, and ufw
`sudo ufw allow from 192.168.1.0/24 to any port 5353 proto udp`.

`--no-announce` (or `announce = false` under `[server]`) turns it off;
devices then need the address configured. The startup block says which:
`announce on` or `announce off`.

### The server will not open itself up without a token

Binding a non-loopback address without `--token` or `--token-auto` is a
startup failure, not a warning:

    refusing to bind 0.0.0.0: a token is required to serve a
    network-reachable address.

The thing being prevented is severe and has no local symptom: an
endpoint on your network that moves your mouse, reachable by anything
that joins the Wi-Fi. Once set, the token is required on *every*
endpoint — the client page, the marker sheets, `/cursor/move`, and the
frame socket. A browser presents it once, as the `?token=` in the URL
the server printed; the response sets it as a cookie (HttpOnly,
SameSite=Strict, Secure under `--tls`), and the page then removes it
from the address bar and never puts it in a URL again — the cookie
rides every later request, including the WebSocket handshake. A
request authorized by the cookie alone is refused if its `Origin` is
not the server's own. Clients without cookies (the ESP32-CAM, curl)
keep using `?token=`, or `Authorization: Bearer` over HTTP.

Wherever the token does still appear in a URL, uvicorn's access and
connection log lines show `token=***` instead of its value — for wrong
tokens too. The startup banner is the one place it is printed, on
purpose. A reverse proxy in front of the server keeps its own logs.

Loopback with no token keeps working exactly as before. Nothing is
exposed, so nothing is demanded.

### Wire protocol

One binary WebSocket message per frame, to `/ws/frames`:

    [8 bytes: float64 LE, client capture time in ms][JPEG bytes...]

A frame may arrive as one message split into fragments — the ESP32-CAM
sends the header and the JPEG as two, to avoid copying the JPEG — and is
reassembled before the server sees it; the bytes are identical.

Text messages on the same socket carry JSON — telemetry from the server,
control from the client. The trigger lands there without needing a
second connection or any change to frame handling, and names the frame
it was aimed with by that frame's header timestamp (`frame_ms`), which
is why the timestamp has to be one the server has seen verbatim.

A gun's side buttons send the same, by name, `a` or `b`:

    {"type": "button", "button": "a", "state": "down", "frame_ms": 5123.4}
    {"type": "button", "button": "a", "state": "up"}

The message never says what the button does: that is
[the server's setting](#the-guns-side-buttons).

JPEG rather than a video codec: `MediaRecorder` produces chunks whose
boundaries do not align to frames, so the server would have to demux a
running stream to recover the per-frame images the pipeline needs. JPEG
costs bandwidth and buys frame clarity — and it is what the rendered
fixtures already are, so a fixture file is a wire payload, and the
end-to-end test streams the checked-in frames down a real socket and
asserts the cursor track is *identical* to replaying them from disk.

The timestamp is the moment of capture, and is echoed back untouched.
The server cannot compute round-trip time itself — the two clocks share
no epoch — so the phone subtracts against its own monotonic clock and
reports the result back. Because the stamp is taken at capture, that
figure includes encoding: it is capture-to-report latency, what the
player actually feels. The server also differences consecutive stamps
to time aim smoothing (see "Aim smoothing").

### Frames that arrive too fast are dropped, newest first

If the pipeline falls behind, the server keeps only the most recent
unprocessed frame and discards whatever was waiting. It does not queue.

A queue turns a throughput shortfall into unbounded, monotonically
growing lag: ten seconds into a session the cursor follows where you
aimed a second ago, and it never recovers. Dropping costs nothing,
because the frame being discarded is strictly worse information than the
one replacing it. The client applies the same rule one hop earlier,
skipping a capture when the socket's `bufferedAmount` has not drained.

Every drop is counted and reported rather than hidden.

### Telemetry

The phone displays, per frame: round-trip time, markers detected,
normalized aim point (flagged when extrapolated), frames sent /
processed / dropped / failed, and server-side decode and solve times.

Every report, and `GET /sessions`, also counts the presses of the trigger
(`triggers`) and of each side button (`buttons`, as `{"a": 2, "b": 0}`). A
side button is counted whatever it is set to, `none` included, so the count
shows whether it is wired right.

**No latency figure has been measured yet.** This change builds the
instrument; reading it needs a real phone on a real network. Locally,
decode and solve are each around 5 ms on the 1280x720 fixtures, which
bounds the PC-side cost and says nothing at all about the hop. README's
condition for moving to WebRTC is that WebSocket latency proves too
high — that is now a measurement rather than an assumption.

Every capture default (resolution, rate, JPEG quality, exposure value)
is a guess made without hardware. They are all in `CONFIG` at the top of
`capture.js`, and the telemetry exists to replace them.

Still absent, deliberately: **no filtering and no dropout decay.** An
unsolvable frame leaves the cursor where it was rather than inventing a
position; holding the last good pose and decaying it needs state the
per-frame path does not have, and is the next thing to build.

### Saving what just happened

The server keeps each session's last 10 seconds of frames in memory
(`--record-seconds`, 0 disables; capped at `--record-max-mb`, default
64). **Save last few seconds** on the phone — or `POST /recordings` for
a device with no screen — writes them, byte for byte, to
`.boresight/recordings/<timestamp>/` with a fixture-style
`manifest.json` (plus client timestamps, triggers and each frame's live
result, and the session's lens and zero) and the `markers.toml` in
use. It replays like any fixture, with the session's lens and zero
applied so the track matches what was seen live (`--no-calibration`
replays the raw camera aim):

    uv run python -m boresight.pipeline .boresight/recordings/<timestamp> --dry-run

A recording holds whatever the camera saw, and never the token.

## The ESP32-CAM client

An AI-Thinker ESP32-CAM inside the shell replaces the phone: the OV2640
is the barrel camera, and the shell's own trigger microswitch, wired to
a GPIO, is the trigger. It connects to the same `/ws/frames` socket and
sends frames in the same wire format, so nothing between the socket and
the cursor knows which device is aiming. It identifies itself with a
`hello` message, which is how the server's logs tell the two apart.

**Running on a board since November 2026.** On an AI-Thinker board
(ESP32-D0WD-V3, OV2640, 2 MB PSRAM) it streams 1024x768 at about 12.5
frames a second with a 140–220 ms round trip, aims at on-screen markers,
and its trigger reaches the server. Setup mode, discovery, updating over
Wi-Fi and falling back from a firmware that does not start have all
been checked on it. The wire format, debouncing, pin checks, back-off
and LED patterns are also unit-tested on the host
(`firmware/boresight-cam/test_host`), and the emulator suite covers the
rest without a board. The camera defaults — resolution, frame rate,
exposure — work but are not tuned.

### Wiring

| Connection | Pin | Notes |
| --- | --- | --- |
| Trigger microswitch | GPIO13 ↔ GND | Internal pull-up, so two wires and no resistor |
| Side button A | GPIO14 ↔ GND | Optional, wired the same way. [Set on the server](#the-guns-side-buttons); unset, a right click |
| Side button B | GPIO15 ↔ GND | Optional, likewise; unset, it does nothing |
| Status LED | GPIO33 | The on-board red LED |
| Power | 5V and GND | At least 1 A; a 470–1000 µF capacitor across 5V/GND at the board stops brown-outs |

![Trigger wiring: one side of the button to IO13, the other to the GND two pins above it, beside 5V, both on the same row](firmware/boresight-cam/docs/trigger.svg)

The button's two legs go to IO13 and the GND two pins above it, either
way round; any normally-open push button or microswitch will do. With no
button wired yet, a jumper wire between the same two pins does the same
job, for instance held there through a reset to open [setup
mode](#setup-mode).

Side buttons need firmware 0.2.0 or later: the server logs a gun's version
when it connects. With nothing wired to their pins they are never pressed.
To use the pins for something else, set the button's GPIO to −1 in
`menuconfig`.

Everything else is taken, and the firmware refuses at boot to put a
button anywhere but GPIO13, GPIO14 or GPIO15. GPIO0, 2, 12 and 15 are boot
straps — **GPIO12 pulled high at boot selects 1.8 V flash and the board
will not start**, while GPIO15 held low only silences the chip's own boot
messages — GPIO1/3 are the serial console, GPIO16 is PSRAM,
GPIO4 is the white flash LED, and the camera has the rest.

Inside a shell the PCB antenna loses range. The board has a u.FL
connector for an external antenna, selected by moving a 0 Ω resistor
next to it.

The [printed case](#the-printed-case) holds the board in a nose on its
muzzle, antenna down and well clear of every bolt, and wires it as above
through plugs on the board's own header pins: the trigger to GPIO13 and
GND through the hub, the hub's regulator to 5V and GND with the capacitor
in the nose, and a light guide from the GPIO33 LED to a window on top.

### Configure and flash

Start the server bound to the network, as for the phone. It prints the
device's settings below the phone URL:

    uv run boresight --host 0.0.0.0 --token-auto

    Open this on the phone:  http://192.168.1.20:7331/?token=xK3f...

    For a device (ESP32-CAM), configure:
      host    192.168.1.20   (or leave it empty: this server is announced)
      port    7331
      path    /ws/frames
      tls     off
      token   xK3f...   (this run only: --token-auto; a device needs --token)
      announce on

A token generated by `--token-auto` changes on every start; a device
needs a fixed one, so pass `--token` with a value of your own once it
works. Those values go into the device in [setup mode](#setup-mode),
from a phone, after flashing. They are not build settings: no board
image carries a Wi-Fi password, server or token.

**Flash from the browser** — nothing to install but desktop Chrome,
Edge or Firefox (Web Serial). Wire the adapter as below, then open the flashing page
of the [project site](https://akay7.github.io/Boresight/flash/), which
offers the latest release's generic image: no Wi-Fi, server or token
built in, so the board starts in setup mode.

To flash a build of your own, serve the site from your checkout — its
flashing page then offers what `firmware/boresight-cam/tools/idf.sh device
build` last built:

    uv run --group docs mkdocs serve      # http://127.0.0.1:8000/Boresight/flash/

`localhost` is a secure context, so Web Serial works there with no TLS.
The flasher is part of the site, not of the Boresight server: flashing a
camera and aiming with it are separate programs.

The page walks through it: fit the jumper and press RST, **Connect**,
pick the adapter's port, install, then remove the jumper and press RST.
Leave "erase" unticked to keep the settings stored on the board; erasing
removes them too. Safari, phone browsers and VS Code's built-in browser
have no Web Serial: the page offers the image files instead.

Each release also has the files on its GitHub Release page: the four
parts the flashing page writes, and `boresight-cam.bin`, the app image
that [setup mode takes as a firmware update](#updating-the-firmware-over-wi-fi).

**Or from the command line**, then set the network in setup mode as
above:

    cd firmware/boresight-cam
    idf.py set-target esp32
    idf.py -p /dev/ttyUSB0 flash monitor

**Without ESP-IDF**, build in its container and write the result with
[esptool](https://docs.espressif.com/projects/esptool/en/latest/esp32/),
which `uvx` fetches for the one run:

    cd firmware/boresight-cam
    tools/idf.sh device build            # needs Docker or Podman
    cd build
    uvx esptool -p /dev/ttyUSB0 --chip esp32 write-flash @flash_args

This too keeps the settings stored on the board. The warnings about
deprecated options are harmless.

The ESP32-CAM has no USB port: flash through a 3.3 V USB-serial adapter.
Four wires carry power and serial, with TX and RX crossed over, and a
jumper from IO0 to the GND beside it starts the board in its bootloader.
Remove the jumper and press RST to run what you flashed. An adapter that
shows up as `/dev/ttyACM0` rather than `/dev/ttyUSB0` needs that port in
the commands above.

![Flashing wiring: the adapter's 5V and GND to the board's 5V and GND on the 5V side, its TX to U0R and RX to U0T on the 3V3 side, and IO0 jumpered to the GND beside it](firmware/boresight-cam/docs/flashing.svg)

- Leave the adapter's BOOT and EN unconnected: the board's header has no
  EN pin, so the jumper does their job.
- VCC is an output: never feed power into it.
- If the board does not answer, move the GND wire to another GND pin.
- On an adapter made for the ESP-01, with a socket for that module, the
  labels are usually the module's own pins: TX is then where the board's
  U0T goes and RX where its U0R goes, not crossed. If esptool cannot
  connect with the jumper on and RST pressed, swap the two wires.
- If the adapter has no 5V pin, wire its 3.3 V to the board's **3V3**
  pin instead, and check every wire before plugging the adapter in.
  That is enough to flash, but not to run: an ESP-01 adapter's 3.3 V
  output browns the board out once its radio is busy, for instance as
  soon as setup mode opens its network. Run it from 5 V.

In the printed case the board needs none of this wiring: a plug on its
header's 3V3 side, pins 3-8, runs to a debug socket and a BOOT button on
the nose's top. The socket's pins are GND, nc, nc, RX, TX, nc, the common
FTDI order, so the adapter plugs straight in; VCC stays unconnected and the
gun powers the board. Hold BOOT while switching the gun on to flash, and
plug in at any time to read the log.

`firmware/boresight-cam/README.md` has the details, and the firewall
section above applies unchanged.

A build's configuration (`idf.py menuconfig`: camera, pins, TLS) is saved
to `sdkconfig`, which is gitignored. It holds no secret: the network and
token are set in setup mode.

### TLS, and what plain text costs

The phone needs TLS because browsers only expose the camera in a secure
context. The device has no such rule, so plain `ws://` works — but then
the token crosses the Wi-Fi readable by anything on it, and the token is
what stands in front of your mouse.

With `--tls`, enable **Connect over TLS** in `menuconfig` and copy the
server's certificate into the firmware before building:

    cp .boresight/server.crt firmware/boresight-cam/main/server_cert.pem

The device trusts that certificate and no other: a different server
fails the handshake before the token is sent. The server prints the
certificate's SHA-256 under `sha256` at startup and the device logs the
same figure at boot, so a certificate regenerated since the device was
flashed shows up as two lines that do not match, rather than as a
connection that just fails. The server regenerates its certificate when
the PC's address changes to one it has not covered before, and says so
at startup; copy it in and reflash again then (a DHCP reservation for
the PC avoids that). One `--tls` server serves a phone and a device at
the same time.

TLS costs the classic ESP32 a multi-second handshake and some heap; that
is a one-off per connection, not per frame.

### Setup mode

Everything the device needs to know — Wi-Fi, server, token, camera
tuning — can be set from a phone, with no rebuild and no adapter. The
device opens setup mode at boot:

- by itself, when it has no Wi-Fi network stored: a newly flashed or
  erased board, or one reset to its defaults;
- when the trigger is held for 5 seconds from power-on or reset. The LED
  switches to two flashes every 2 seconds the moment the hold is long
  enough: let go then. No trigger wired yet? Hold a jumper wire between
  IO13 and GND instead (see [Wiring](#wiring)).

In setup mode the device stops streaming and opens a Wi-Fi network of its
own, `Boresight-` and four hex digits from its MAC address, with no
password. Join it from a phone and the setup page opens by itself, as a
hotel Wi-Fi login does (or open <http://4.3.2.1/>). The address is
deliberately not a `192.168.x.x` one: given a private address for its
sign-in check, an Android phone skips the check and reports "no
internet" instead of offering the page. The network has no internet, so
the address collides with nothing. On the bench the sign-in page came up
about a second after an Android phone joined, and after **Save and
restart** the board was streaming again about 20 seconds later,
including finding the server. The page offers:

| Setting | Notes |
| --- | --- |
| Network, password | Pick from the networks in range or type a name; 2.4 GHz only |
| Address, port | Leave the address empty to find the server on the network (see below) |
| Token | Letters, digits and `- . _ ~` only: it travels in the socket URL |
| Resolution, JPEG quality, frame-rate cap, exposure, gain | Within the ranges `menuconfig` allows |

Nothing is stored unless every field is valid; the page names any that
are not. The stored password and token are never shown — the page says
only whether each is set — and leaving their field empty keeps them.
**Save and restart** stores the settings and restarts into normal
operation; **Reset to build defaults** forgets everything stored, the
Wi-Fi, server and token included, so the board restarts straight back
into setup mode. The page also installs a new firmware: see
[Updating the firmware over Wi-Fi](#updating-the-firmware-over-wi-fi).

The network is temporary. It closes when you save, or 10 minutes after
it opened with nothing saved: a configured board then goes back to
work with its settings unchanged, and an unconfigured one stops with the
error flashes until it is reset.

The Wi-Fi network, server and token exist only as stored on the device;
the port is 7331 until set. The camera's values default to the build's
(`menuconfig`) until set on the device. The boot log says where each
value came from:

    settings: wifi "home" (device), password set (device)
    settings: server not set: discover, port 7331 (default), token set (device)
    settings: camera 1024x768 (build), quality 15 (device), ...

A board flashed before this, with its network in `menuconfig` rather
than stored, starts in setup mode after the update: enter the network
once from a phone. A board set up through setup mode keeps everything.

**What it costs.** The setup network is open and the page is plain HTTP,
so for those few minutes anyone in radio range could read the Wi-Fi
password and token you type, or submit settings of their own. Hence the
trigger hold on a configured board, the 10-minute limit, and closing on
save. It is the same trade-off as the plain-text token, below.

### Finding the server without its address

With the address left empty, the device looks for the server's
[announcement](#announced-on-the-local-network) before every connection
attempt and connects to the first one it finds, so a PC whose address
changes needs no device reconfigured. Its serial log shows what it found:

    link: no server address: looking for _boresight._tcp
    link: found "Boresight on gaming-pc" at 192.168.1.20:7331 (tls 0)

With none announced it keeps looking, with the usual back-off and the
connecting pattern. A configured address always wins, so with two servers
on one network, set it. A server whose TLS setting differs from the
build's is refused rather than worked around — a plain-text build never
sends its token to a TLS server, nor a TLS build to a plain one — and
the log says which:

    link: 192.168.1.20:7331 requires TLS, and this build connects in plain text: rebuild with TLS, or give the address of a plain-text server

### Updating the firmware over Wi-Fi

Setup mode's page also takes a new firmware: under **Firmware**, choose
the app image — `firmware/boresight-cam/build/boresight-cam.bin` after
`tools/idf.sh device build`, or the release's `boresight-cam.bin` — and
**Upload and restart**. The device writes it to the firmware slot it is
not running from, so the running one is untouched until the new one is
complete and checked, then restarts into it. Settings stored on the
device are kept.

It refuses, saying why on the page, anything that is not a complete
Boresight camera firmware for a board: another file, a bootloader or
merged image, another project's firmware, an emulator build, or an upload
cut short. A new firmware is kept only once it has reached the server or
setup mode; if it resets before that, the board returns to the previous
one by itself, and the boot log says so:

    ota: update to 0.2.0 in ota_1 did not start: rolled back to 0.1.0 in ota_0

**One flash over the adapter first.** Updating over Wi-Fi needs the
two-slot flash layout (`partitions.csv`) and a bootloader that can roll
back. A board flashed before them has neither, so it takes one more flash
over the adapter, without erasing: settings stored on the device sit in
the same place in both layouts and survive. Every update after that is
over Wi-Fi. A build configuration made before the change refuses to build
until it selects the new layout, and says which three settings to change.

### Watching a camera that has no screen

The status LED is the only display on the gun:

| LED | Meaning |
| --- | --- |
| Slow blink (1 Hz) | Joining Wi-Fi |
| Fast blink (4 Hz) | Connecting to the server |
| Three flashes, pause | Configuration, token or certificate error — read the serial log |
| Solid | Streaming, and the last frame solved |
| Brief flash each second | Streaming, but the last frame did not solve — no markers in view |
| Two flashes every 2 s | Setup mode: join the `Boresight-XXXX` network from a phone |

Everything else is on the server. Its log names the device:

    client identified: esp32-cam 192.168.1.37:52110 (version 0.1.0, frames 1024x768)

and `GET /sessions` lists every connected client with the same telemetry
the phone displays — frame counts, drops, round-trip time, the last
outcome and trigger count — readable from any browser or `curl`:

    curl 'http://192.168.1.20:7331/sessions?token=xK3f...'

A wrong token is refused during the handshake (HTTP 403). The device
shows the error pattern and waits 30 seconds between attempts instead of
hammering the server; a lost network or a restarted server is retried
from 1 second, backing off to 30. The server's log names the cause: a
token that differs from the server's, and, when the server was started
with `--token-auto`, that its token changed on that start and wants a
fixed `--token` instead. The device details it prints mark such a token
"this run only".

### Frames and the trigger

The camera driver keeps only the newest frame, so the device has the same
newest-wins rule as the server one hop earlier. Frames are sent at no
more than the configured rate (20 fps by default); a frame that cannot
start sending within the send timeout (200 ms) is skipped and counted,
never retried. One that fails halfway through leaves half a message on
the wire, which cannot be taken back, so the device reconnects.

The trigger is debounced (10 ms) and sends one `trigger` `down` on press
and one `up` on release, so holding it holds the button and drags. The
`down` names the last frame sent on the connection (`frame_ms`), so the
server fires at that frame's aim rather than at the smoothed cursor. Contact
bounce sends nothing extra. Each message waits at most for the frame send
already in progress, so never longer than the send timeout. A press while
disconnected is discarded rather than sent later, when the cursor would be
somewhere else. A release is sent only on the connection that carried its
press; after a reconnect the server has already let go.

If a phone has turned the debug view on, new sessions inherit it and the
server's per-frame reports grow to kilobytes. The device ignores reports
that large rather than assemble them, so its LED and round-trip reports
pause until debug is off again; the serial log says so.

### Resolution

The default is 1024×768. Detection needs roughly 25 px across a marker,
and with the stock lens at about 3 m an 80 mm marker is ~25 px at
1024×768 but ~18 px at 800×600. Measured on the Blender scene rendered as
the ESP32-CAM sees it (`tests/fixtures/esp32cam_video/`):

| Resolution | Marker width | Frames extrapolated | Aim error, max |
| --- | --- | --- | --- |
| 800×600 | 18 px | 12 of 20 | 276 mm |
| 1024×768 (default) | 25 px | 0 | 2.9 mm |
| 1280×720 | 31 px | 0 | 2.2 mm |
| 1600×1200 | 39 px | 0 | 1.8 mm |

The price is frame rate: above 800×600 the OV2640 switches to a slower
full-array mode, roughly halving it. 800×600 is worth choosing in
`menuconfig` only with bigger markers (about 110–120 mm at 3 m) or closer
play; 1280×720 adds margin but crops the top and bottom of the view. The
scene models neither motion blur nor rolling shutter, both of which
favour the faster mode, and no frame rate has been measured on a board.

### Without a board

The firmware builds and runs with nothing installed but Docker:

    firmware/boresight-cam/tools/idf.sh device build
    firmware/boresight-cam/tools/idf.sh emulator build
    firmware/boresight-cam/tools/run-emulator.sh

The emulator is Espressif's open-source QEMU. It has no camera sensor or
Wi-Fi radio, so the emulator build substitutes rendered frames of the
Blender scene as the ESP32-CAM sees it, QEMU's emulated Ethernet, and
console commands (`press`, `release`, `click`) for the trigger pin.
Everything above those is the code a board runs: the frame socket,
fragmented sends, `hello`, `rtt`, the debouncer, trigger hold,
reconnecting and token refusal. An opt-in pytest suite boots it against
the real server:

    BORESIGHT_EMULATOR_TESTS=1 uv run pytest tests/test_firmware_emulator.py

It says nothing about the sensor, Wi-Fi, the LED or timing. See
`firmware/boresight-cam/README.md` for the details.

## The Raspberry Pi gun

A Raspberry Pi Zero 2 W with a camera is a gun that needs nothing else.
It runs the same detection, solve, smoothing and aim-hold as the server,
on the Pi, and presents itself to whatever it is plugged into as a USB
absolute mouse: a PC, a console, an Android box, with no software and no
network on the host. The trigger is a button on a GPIO and holds the primary
button down, as on the other cameras.

The server is not involved, so there is no web page, no settings API and no
on-screen zeroing on the Pi. The marker layout is a file (`markers.toml`,
the server's format), and a lens calibration or zero made on the server can
be copied over; without them the aim is uncalibrated.

It can also aim at the display it drives itself (`output = "local"`), for
example a TV on its HDMI port while any emulator runs on its desktop. It
then uses the server's own on-screen overlay and uinput pointer, so the
emulator reads it as the mouse, exactly as with a phone on a PC.

It installs like Boresight anywhere, and no script installs a system
package:

    uv sync --extra gun              # on the Pi, in a checkout
    sudo deploy/pi/install.sh        # USB output only: gadget and boot service

The camera is a CSI camera, read through the `rpicam-vid` program Raspberry
Pi OS ships, or a USB webcam, through OpenCV; `[camera] source = "auto"`
picks the CSI camera where `rpicam-vid` exists. The system dependencies to
install yourself, and the full walkthrough — wiring, configuration, power
and what to do when the host sees nothing — are in
[deploy/pi/README.md](deploy/pi/README.md).

**Never yet run on a Pi.** The report format, pin rules, debouncing, aim
path and failure handling are tested on an ordinary computer (`boresight-gun
--emulate`, and `tests/test_gun_*.py`), and the pipeline imports with only
OpenCV and NumPy installed. The `rpicam` source runs against a stand-in
`rpicam-vid`, and the `webcam` source against a video file. Real cameras,
the GPIO adapters, the gadget script and the frame rate on a Cortex-A53 are
unmeasured.

Install on a PC with `pip install boresight` for the aim pipeline alone, or
`pip install 'boresight[server]'` for the server.

## Lens calibration

Wide phone lenses and the OV2640 bend straight lines, which skews the
homography most near the frame edges. Once a camera is calibrated, its
detected marker corners (and the frame centre) are run through
`undistortPoints` before the solve. Until then every frame is solved
exactly as before.

1. Open `/markers/charuco` and print the board at any size (stick it to
   something flat), or show it full-screen on a monitor.
2. While streaming, press **Calibrate** on the phone. For a camera with
   no screen, run `curl -X POST https://<server>/calibration` (with the
   token), naming `{"address": ...}` from `GET /sessions` when more than
   one session is connected.
3. Move the camera so the board appears everywhere, **right up to the
   frame edges and corners**, tilted, near and far. After 20 different
   views the server fits the lens and reports the RMS reprojection error
   (it accepts ≤1.5px; good ones are well under 1px).

Results are kept in `.boresight/lenses.json`, one per client kind,
camera and resolution, and apply from the next frame. `GET /calibration`
lists them. Delete the file to go back to uncorrected aim. Full
`solvePnP` pose estimation on top of the intrinsics is future work.

## On-screen markers

Instead of printing the tags and sticking them to the bezel, draw them
on the display. This is the Sinden approach with ArUco instead of a
white frame, and it removes three costs at once:

- **Nothing to print** at a verified physical size, and nothing to cut
  or tape to a television.
- **Nothing to measure.** The positions are known exactly in pixels, so
  the marker-map calibration milestone does not apply.
- **No exposure problem.** The tags are emissive, so the dominant
  failure mode in "Known failure modes" — paper beside a bright panel,
  auto-exposure chasing the screen, tags underexposing to mud — is not a
  failure mode they have.

It also relieves the minimum working distance. Printed tags sit
*outside* the panel, so a close camera loses all of them: measured at
zero detected markers below 1400mm. On-screen tags sit inside the
panel, so a close camera keeps seeing them.

    uv sync --extra overlay
    uv run boresight

Then tap **On-screen** in the Markers row on the phone. The server
starts the overlay, learns the display size from it, and switches the
solver to match — no second terminal, no restart, and no resolution to
get right by hand. Tap **Printed** to stop it.

The switch reaches a phone that is already streaming, on the next
frame, so you can flip between the two while aiming and watch the
difference.

Starting the overlay this way needs the server running **inside the
desktop session**, not headless — it has to reach a display. A server
that cannot will say so on the phone rather than failing quietly.

You can also run the overlay yourself and select the layout at startup,
which is what a scripted or headless deployment wants:

    uv run boresight-overlay                   # one terminal
    uv run boresight --markers screen:1920x1080

`--markers` takes `file` (the shipped printed layout, the default),
`file:<path>` for one of your own, or `screen:<W>x<H>`. Printed and
on-screen markers are alternatives, not a migration — nothing about the
printed path changed.

### What it costs

About **6.5% of the picture**, near-constant across resolutions,
occluded by eight tags and their quiet-zone patches. Only those patches
are painted; the rest of the display shows through untouched.

The tag size is derived from README's own sizing table rather than
picked — roughly 3px per bit cell over a 6x6 grid, allowing for the
display filling part of the camera frame — and works out at 4.5% of
screen width. Override with `--tag-px` if your playing distance is
unusual.

| Display | Tag | Inset | Occludes |
| --- | --- | --- | --- |
| 1280x720 | 58 px | 14 px | 6.4% |
| 1920x1080 | 86 px | 22 px | 6.5% |
| 2560x1440 | 115 px | 29 px | 6.5% |
| 3840x2160 | 173 px | 43 px | 6.5% |

### A monitor whose panel isn't detected

The overlay avoids desktop panels and docks automatically, by asking
the windowing toolkit for the display's available area. On a
multi-monitor Linux/X11 or XWayland setup this can under-report: the
`_NET_WORKAREA` property it reads is one rectangle for the whole
virtual desktop rather than one per monitor, so a monitor whose panel
happens to fall outside that single rectangle's reserved band is
reported as having no reservation at all — confirmed on a real
multi-monitor machine, where a taskbar visibly covered a tag near a
monitor's edge despite the overlay's own log reporting nothing
reserved there.

`--extra-margin-px` shrinks the auto-detected area by that amount on
every side, on top of whatever was already found — zero by default, no
effect unless set:

    uv run boresight-overlay --extra-margin-px 50

Threaded through the server too, for the normal (phone-driven) way of
starting on-screen markers:

    uv run boresight --overlay-extra-margin-px 50

The CLI flag only sets a starting value (it overrides a saved one), though — judging whether a tag
now clears a taskbar means looking at the display, which is where the
phone is, not the machine running the server. The phone client's
Markers row has a `−`/`+` stepper for it next to the source buttons:
adjusting it takes effect immediately, restarting the overlay with the
new margin if on-screen markers are currently active (`POST
/markers/overlay-margin`), with no need to touch the server directly.

### The overlay is transparent to input

Every mouse and keyboard event passes straight through to whatever is
underneath. That is not a convenience feature — it is the only reason
this can work at all. Boresight injects its clicks *at the aim point*,
which is on the display the overlay covers, so an overlay that accepted
input would swallow every shot the gun fired. It would be shooting its
own overlay.

### Platform support, and where it stops

| Platform | Status |
| --- | --- |
| X11 | Supported |
| Windows | Untested. Qt's `WS_EX_TRANSPARENT` path should work, but has never been run; the cursor backend exists (see "Cursor injection") |
| Wayland — KDE, sway, Hyprland | Supported (layer-shell) |
| Wayland — GNOME | **Not possible.** Mutter does not implement `wlr-layer-shell`, so no client can place a surface above other windows |
| macOS | No overlay backend; it refuses to start. Use printed markers (the cursor backend works regardless) |

Where it cannot work the overlay refuses to start and says why, rather
than showing a window that renders but sits in the normal stacking
order and eats input. That failure would look like a Boresight bug
instead of a compositor limitation.

**No overlay can draw above a fullscreen-*exclusive* application**, on
any platform. Run emulators borderless-windowed. This is the same
constraint noted in "Cursor injection" for synthetic events reaching
fullscreen-exclusive titles.

The obvious objection is that FPS counters manage it — RTSS, the Steam
and Discord overlays, MangoHud. They do, by not being overlays: they run
*inside* the game process and hook the presentation call
(`IDXGISwapChain::Present`, `vkQueuePresentKHR`), drawing into the back
buffer before it reaches the display. That approach also sidesteps the
Wayland limitation above, and is exactly what "Vulkan present overlay"
below does for titles that present through Vulkan (natively, or via
DXVK/VKD3D-Proton). It does not help a software-rendered emulator,
which presents no swapchain to hook, or anything presenting outside
Vulkan (wined3d's OpenGL path); the window overlay and printed markers
remain the answer there.

## Vulkan present overlay

A second on-screen-markers backend, for exactly the case above the
window-based overlay cannot reach: a title running **exclusive
fullscreen**, where the compositor is bypassed entirely and there is no
window stack for an overlay window to sit above — hit in practice on
Blue Estate (Unreal Engine 3 over Proton/DXVK, `Fullscreen=True`), whose
window carried every correct "stay on top" property and still never
appeared on screen. This backend draws the same marker patches
`render_overlay` computes, but from *inside* the game's own process, by
hooking `vkQueuePresentKHR` through a Vulkan explicit layer — the same
mechanism MangoHud, RenderDoc and the Steam overlay use. It covers any
title that presents through real Vulkan calls, which includes
DXVK/VKD3D-Proton-translated D3D9/11/12 titles as well as native Vulkan
ones.

It is a separate, optional native component, not part of the default
install — building it needs a C compiler and CMake, not just `uv sync`:

    cmake -S native/vulkan_overlay -B native/vulkan_overlay/build
    cmake --build native/vulkan_overlay/build

Then, per game, in Steam's launch options:

    /path/to/Boresight/.venv/bin/python -m boresight.overlay.vulkan_backend --screen 1920x1080 -- %command%

Steam runs launch options from the game's own install directory, in a
plain environment with no `uv`/venv context — `uv run` there can't find
which project to use and fails with `ModuleNotFoundError: No module
named 'boresight'`, so the game never launches at all. Calling the
venv's own `python` by its full path sidesteps that entirely
(`uv run --project /path/to/Boresight python -m ...` also works, if
you'd rather keep using `uv run`).

This is always **per-launch, explicit activation** — an explicit Vulkan
layer, named in `VK_INSTANCE_LAYERS` for one process, never installed
system-wide as an implicit layer that would run for every Vulkan
application on the machine. A title that does not present via Vulkan,
or a system with no compatible Vulkan loader, gets the same actionable
message pattern as the window overlay's own refusals, naming this
backend's alternatives — the window overlay or printed markers — rather
than silently drawing nothing.

Full detail — the build, the manifest, manual verification against
`vkcube`, and the present-hook's design — lives in
`native/vulkan_overlay/README.md`.

## The printed case

A modular, printable case for both self-contained guns lives in
[hardware/case/](hardware/case/README.md). **It cannot be built yet:** a
review found parts that do not go in and wiring that can damage a board.
Only the small ESP32-CAM gun there can, and that README says why. Its
bones (receiver, barrels, grip and rear cap) join at ports, and steel bolts through the plastic
hold every bone, module and cover: no printed hook or latch holds
anything. It takes either board kit: the ESP32-CAM in a nose on the
muzzle, or the Pi Zero 2 W on a sled in the barrel behind a Camera Module 2
or 3, its HDMI and USB plugging in through a window under the barrel. The
grip takes a 4×AA, 4×AAA, 18650 or USB-tether drawer, for either board;
the trigger in the grip is a blade on an M3 pivot bolt or a push button,
with an MX-style keyboard switch or a lever microswitch; a vibration motor,
recoil solenoid or haptic LRA and, on the Pi, Start and Select buttons are
optional; and two cover styles change how it looks. A hub above the grip
holds the regulator, the power switch and a socket for every module's
lead. It comes apart with one hex key.

It is generated from code (build123d) and checked by computer for bed
fit, support-free printing, interference with every part, the bolts'
clearance from everything that works, the antennas, the camera's view and
the covers' keep-out zones. It has never been printed. The trigger, LED
and power use the pins the firmware and the Pi gun already default to:
GPIO13 on the ESP32-CAM; GPIO17 (pin 11) and GPIO27 (pin 13) on the Pi.

    cd hardware/case
    uv sync
    uv run boresight-case build --all --out dist

CI builds every shipped configuration and keeps them as one downloadable
parts library: every distinct part's STL, 3MF and STEP once, and each
configuration's bill of materials and exploded view.

## Repo layout

Target layout for the full pipeline — some of this doesn't exist yet.
Everything not marked `# future` is built; see "Running the server",
"Homography solving (standalone)", "Frame to cursor" and "The phone
client" above.

Data files live **inside** `src/boresight/`, not beside it. The wheel
packages that directory and nothing else, so a layout or client file
one level up works from a checkout and 404s from an installed copy —
a defect invisible to a test suite that always runs from a checkout.

    boresight/
      pyproject.toml
      src/boresight/
        config/
          markers.toml        # id -> (x, y) in screen mm; reference layout
        web/
          index.html          # phone client: capture, status, telemetry
          capture.js          # getUserMedia, JPEG encode, WebSocket send
        server.py             # HTTP + frame socket, serves web/ to the phone
        stream.py             # frame codec, drop slot, per-session counters, live sessions
        netaccess.py          # bind address, shared token, TLS certificate
        settings.py           # settings file, precedence, live tuning store
        settings_routes.py    # GET /settings, live changes, save
        detect.py             # ArUco detection + subpixel corner refinement
        marker_map.py         # markers.toml -> id to screen-plane corners
        markers.py            # printable marker SVG, served over HTTP
        solve.py              # homography, RANSAC, aim point
        lens.py               # lens model, undistortPoints, .boresight/lenses.json
        calibration.py        # ChArUco board and per-session lens calibration
        pipeline.py           # frame -> detect -> solve -> normalize -> inject
        layout_source.py      # printed layout or on-screen, by config
        overlay/
          layout.py           # where on-screen tags go (shared by both sides)
          render.py           # painting them
          backend.py          # can this platform host an overlay?
          qt_backend.py       # the always-on-top, input-transparent window
        inject.py             # backend by platform, uinput (Linux); SmoothingCursorBackend
        inject_win32.py       # SendInput backend (Windows)
        inject_darwin.py      # Quartz event backend (macOS)
        one_euro.py           # the 1-euro filter SmoothingCursorBackend wraps
        shot.py               # firing at the named frame's unsmoothed aim
        shooter.py            # which session's aim drives the cursor
        zeroing.py            # shoot targets to correct camera-to-barrel aim
        gun/                  # the Raspberry Pi gun: camera + trigger -> USB mouse
        serial_link.py        # future: optional ESP32 HID path
        debug_overlay.py      # future: quads, IDs, reprojection error
      tools/
        map_markers.py        # future: build markers.toml for a real TV
      firmware/
        boresight-cam/        # ESP32-CAM client: camera + trigger over Wi-Fi (ESP-IDF)
          main/               # Wi-Fi, camera, frame socket, buttons, status LED
          components/
            boresight_proto/  # wire format, debouncer, LED patterns -- no ESP-IDF
          test_host/          # host tests for boresight_proto (CMake + CTest)
          tools/              # Docker build and QEMU runner, no ESP-IDF install
          docs/               # wiring diagrams (flashing, trigger): schemdraw scripts and SVGs
        boresight-hid/        # future: ESP32-S3, TinyUSB hardware path
      deploy/pi/              # the Pi gun's installer, USB gadget script, services
      hardware/case/          # the printable modular case (its own uv project)
      tests/
        fixtures/             # rendered frame sequences (Git LFS)

### markers.toml

    screen_width_mm = 1220
    screen_height_mm = 686

    [[marker]]
    id = 0
    x = -120
    y = -120
    size_mm = 80

    [[marker]]
    id = 4
    x = 570
    y = -120
    size_mm = 80

Origin is the top-left of the active display area, x rightwards and y
downwards, in millimetres. Each marker's `x`/`y` is its own top-left
corner. Negative coordinates — and coordinates past the screen size —
mean the tag sits on the bezel outside the panel, which is where all
eight of them are.

`size_mm` is per marker rather than per layout, so the inner ring for
close play can use smaller tags without a format change.

`src/boresight/config/markers.toml` ships the **reference layout**: the
one the checked-in Blender fixtures render and every accuracy figure
below was measured against. It is not a layout for your TV — a real
installation needs its own measurements, which is what the (unbuilt)
marker map calibration tool is for. A test asserts the shipped file and
the fixture manifests stay in agreement, so the config and the rendered
scene cannot drift apart silently.

It sits inside the package and is resolved relative to the module, not
the working directory, so it ships in the wheel and loads the same from
anywhere.

`marker_map.py` loads and validates the file and answers the one
question detection cannot: given a detected marker ID, where are that
marker's four corners on the screen plane? It returns them clockwise
from top-left, matching the order `cv2.aruco` reports detected corners
in, so the two sequences pair positionally.

## Milestones

- [ ] Generate and print markers at verified physical size — `GET
      /markers` and `GET /markers/{id}.svg` (`markers.py`) serve
      print-ready vector tags at exact mm dimensions from the browser;
      verifying a physical print against a ruler is still a manual step
- [ ] Camera intrinsic calibration — ChArUco calibration from the
      live stream is built and tested on synthetic distorted frames
      (see [Lens calibration](#lens-calibration)); not yet measured on
      a real phone or ESP32-CAM
- [x] Web server: phone connects over Wi-Fi, streams video, PC decodes
      frames — the client page, the frame socket, the newest-wins drop
      policy, token auth and TLS all exist and are tested by replaying
      the checked-in fixtures through a real socket (see "The phone
      client"). Never yet run against an actual phone, so every capture
      default is an untested guess and no latency has been measured
- [ ] Detection on a tripod against streamed frames, print raw marker IDs and corners
- [ ] Marker map calibration tool — the file format and its loader
      (`markers.toml`, `marker_map.py`) exist and ship a reference
      layout; measuring a real TV into one is still manual. Only needed
      for printed markers: on-screen markers know their own positions
      exactly (see "On-screen markers")
- [x] Homography solve, print screen coordinates: `solve.py` implements
      `findHomography` + RANSAC + inverse-mapped aim point, tested
      against synthetic correspondences, a synthetic rendered image, and
      a Blender-rendered frame sequence covering per-frame accuracy and
      frame-to-frame coherence (see "Homography solving (standalone)") —
      built ahead of the pipeline above, like cursor injection; not yet
      wired to a real video/detection source
- [x] Frame-to-cursor pipeline: `pipeline.py` composes detection, the
      marker map, the solver and cursor injection into one stateless
      per-frame call, replayable over the checked-in fixtures with
      `python -m boresight.pipeline` (see "Frame to cursor"), and now
      also fed live by the phone over a WebSocket — smoothed by a layer
      below it, not by the pipeline itself (see "Aim smoothing")
- [x] On-screen markers: `python -m boresight.overlay` draws the tags
      over the live display, always on top and transparent to mouse and
      keyboard, with the solver and the renderer sharing one layout
      function so they cannot disagree (see "On-screen markers") — X11
      verified offscreen, never yet run against a camera
- [ ] Debug overlay with per-frame reprojection error
- [x] 1-euro filter tuning: a `CursorBackend` decorator (`inject.py`'s
      `SmoothingCursorBackend`, over `one_euro.py`) smooths aim-derived
      cursor movement before it reaches the OS, with defaults tuned by
      feel rather than measurement; does not affect `POST /cursor/move`
      (see "Aim smoothing")
- [x] Cursor injection scaffolding: FastAPI endpoint moves the OS cursor
      directly (uinput, Linux) — built ahead of the pipeline above as a
      standalone proof; not yet wired to real aim data or Mesen
- [x] Windows (`SendInput`) and macOS (Quartz) cursor injection, tested
      against fakes of the OS calls on Linux
- [ ] Run the Windows and macOS backends on real hardware, test in Mesen
- [ ] On-screen trigger button wired to click injection — the frame
      socket already reserves text messages for it, so it needs no
      second connection
- [ ] Integrate phone mount into shell
- [ ] Wi-Fi latency/jitter measurement and tuning — the instrument
      exists (round-trip time and drop counts are on the phone's
      screen); nobody has read it against real hardware yet
- [x] ESP32-CAM client: `firmware/boresight-cam/` streams over the same
      socket in the same wire format and wires the shell's real trigger;
      the server lists it by name at `GET /sessions` (see "The ESP32-CAM
      client"). Running on a board: streaming, aiming and the trigger
      checked, with setup mode, discovery and Wi-Fi updates
- [ ] (Future) ESP32 hardware HID round-trip path
- [ ] (Future) IMU dropout bridging
- [ ] (Future) Recoil solenoid

Debug optics on the bench. Do not seal anything into the gun until the
detection loop is trustworthy.

## Testing

This is about testing the future detection pipeline once it exists; for
the current server-side pytest suite, see "Running the server" above.

Record 30 seconds through the barrel camera covering fast swings, close
range, extreme off-axis, partial occlusion, and low ambient light. That
clip is the test fixture.

Detector tuning is full of changes that improve one condition and quietly
wreck another. Replaying a fixed capture turns "it feels worse now" into a
detection-rate number. pytest with a rate assertion per condition is
enough.

## Future work

**Dedicated hardware path.** Two independent, separately optional
upgrades — not a pair you need together. The first, an ESP32-CAM
replacing the phone as the barrel camera, is built: see
[The ESP32-CAM client](#the-esp32-cam-client). Separately, an ESP32-S3 with
native USB HID is the option for a genuinely wired, lower-latency
trigger and injection path, and the natural home for IMU dropout
bridging (MPU6050/BNO085) and a recoil solenoid — the plain ESP32 in
ESP32-CAM has no native USB, so it can't do this job itself. A
camera-equipped ESP32-S3 board (e.g. XIAO ESP32S3 Sense) does both on
one chip, if you want both upgrades at once. Sits behind the same
`inject.py` / `serial_link.py` interface, selectable by config flag
alongside the phone path.

**Multi-gun.** Marker detection is per-camera and stateless, so two guns
need no coordination beyond distinct WebSocket connections and device IDs.

## Notes

"NES", "Zapper", and "Duck Hunt" are Nintendo trademarks. This project is
not affiliated with or endorsed by Nintendo. Compatibility with emulators
is described factually; no trademarked terms appear in the project name,
branding, or any distributed artifact.

## License

MIT
