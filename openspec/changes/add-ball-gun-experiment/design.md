# Design

## Context

See proposal.md for why. What shapes the approach:

- The webcam stands still beside the TV and looks at the player. This is the reverse of Boresight, where the camera is on the gun. The marker pipeline does not apply, but `boresight.one_euro`, `boresight.inject` and `boresight.displays` do.
- `experiments/hand` already has a working test window, voice trigger, microphone, cursor output (`Shooter`) and accuracy report. Its aim is a homography from a picture point to the screen.
- The webcam on the development laptop gives 1080p at 30 fps as Motion-JPEG. It allows manual exposure, gain and white balance through V4L2. Its focal length is not known.
- The 2% Milk is a USB keyboard, vendor `5342`, product `3225` in QMK, with `Z` on the top key and `X` on the bottom one by default. Owners can change the keys.
- Reading `/dev/input` needs permission that a desktop user normally does not have.

The numbers below come from a simulated player about 2 m from a 55" TV, with 40 mm balls, a 70° webcam at 1080p, centres found to 0.15 px, and 24 frames averaged per shot. They compare designs. They are not a promise about a real room: lens distortion, motion blur and real colour finding are not in them. Aim error is median / 95th percentile, in mm.

| Case (calibrated from two places unless noted) | Still | Moved 30 cm | Back 40 cm |
|---|---|---|---|
| 3 balls spread, exact measurements | 1 / 2 | 1 / 3 | 1 / 3 |
| Same, ruler 3 mm off | 5 / 12 | 25 / 55 | 31 / 62 |
| Ruler, focal length and ball size all wrong, not corrected | 4 / 10 | 11 / 32 | 17 / 39 |
| Same, corrected during calibration | 1 / 3 | 3 / 7 | 2 / 7 |
| Same, and the player sights 10 mm off | 8 / 17 | 10 / 23 | 12 / 28 |
| Same, player 20 mm off | 17 / 35 | 18 / 42 | 24 / 51 |
| Same, player 20 mm off, calibrated from one place | 26 / 227 | 43 / 173 | 122 / 273 |
| 2 balls in line | 60 / 129 | 52 / 123 | 65 / 150 |
| 3 balls side by side, none further back | 282 / 1082 | 551 / 1188 | 1015 / 3145 |

"Wrong" means 3 mm on the ruler, 5% on the focal length and 8% on the ball size. The two bottom rows used nearly exact measurements.

## Goals / Non-Goals

**Goals:**

- The aim survives the player moving, which the hand experiment cannot do.
- Results that can be compared directly with the hand experiment.
- Everything but the camera, microphone, keyboard and cursor themselves can be tested without hardware.

**Non-Goals:**

- Replacing the marker stack or the hand experiment.
- Motion sensors in the gun, several players, or the NPU. Finding round coloured spots is light work for the CPU.
- A printed ball mount, ball electronics, or firmware for the keyboard. The README describes how to attach and light the balls.
- Systems other than Linux.

## Decisions

### Three or four balls, spread along the barrel

One ball at the muzzle and two further back, out to the sides. The aim direction comes from the depth between front and back, so two balls, or balls side by side, fail as the table shows. A short gun with 11 cm between front and back is nearly as good as 22 cm, but jitters more (5 against 3 mm). A fourth ball does not improve the aim. It is allowed because the aim then survives one hidden ball.

The balls should be lit from inside. The camera can then use a short exposure, which cuts motion blur and keeps the TV's light out of the colours. Unlit balls are allowed, with a longer exposure. LEDs run on plain DC, because a dimmed (pulsed) LED flickers at short exposures.

### A separate project that borrows from the hand experiment

`experiments/balls/`, package `boresight_balls`, command `boresight-balls`, with path dependencies on `boresight` and `boresight-hand`.

- `NoCursor`, `Ears`, `Worker`, `find_camera`, `open_camera` and `show_on` move from the hand's `app.py` to `boresight_hand/desktop.py`, and `app.py` imports them from there.
- `Shooter` gains `press(now)` and `release()` for a held button. `aimed` keeps moving the cursor while it is held, and releases it when the aim is lost for longer than `NEAR_S`. `fire` is unchanged, and does nothing while the button is held.

Alternatives: a mode inside the hand program would mix two kinds of calibration in one window. A third shared package is more structure than two experiments need. Copying the files would let them drift apart.

### Gun description: distances, not coordinates

A TOML file with the ball diameter, the colour names, the muzzle ball and every pair's distance. A ruler measures distances easily and coordinates badly. Three distances fix a triangle completely. Four balls have a mirror image with the same distances. Any three of them fit both, so the tracker remembers which one fits when all four are seen, and calibration tries both and keeps the better one.

Learning the shape by waving the gun would avoid the ruler. In simulation it came out 10 to 20 mm wrong when the apparent ball size was 8% off, which is far worse than a ruler, so it is not used.

### Finding the balls

1. Set the camera by V4L2 controls: manual exposure, fixed gain and white balance, and no automatic frame rate. Read the old values first and write them back at the end. This uses the kernel calls directly, because OpenCV has no control for the automatic frame rate and `v4l2-ctl` is an extra system package.
2. Take a background picture without the gun, then look for new, round, saturated spots. Match them to the colour names by hue. Refuse two colours that are too close.
3. In play, threshold each ball's learned colour near its last place, and in the whole picture when it is lost. Several candidates per colour may remain.
4. Fit a circle to the edge of each spot for its centre and radius. The bright centre of a lit ball is often pure white, so the coloured ring and its filled outline are used, not the average of coloured pixels.

On drawn pictures this finds lit balls to about 0.1 px. An unlit ball has a dark side, so its colour is measured against its brightness. Light from above still makes unlit balls look about 0.7 px too high, but all of them together, which moves the gun by a millimetre and hardly changes where it points.

A trained detector was considered. It needs data that does not exist, and known colours on known shapes do not need one.

### Pose from centres, with size as a weak hint

Least squares over position and rotation, using the ball centres and, with a low weight, their sizes. It starts from the last frame's pose, or from several directions when there is none. Sizes alone are a poor measure of depth, but they are enough to rule out the mirrored solution: in 450 simulated poses up to 40° off axis, none came out wrong.

When a colour has several candidates, the combination that fits the gun best wins. A pose with too large a residual is rejected. With fewer than three balls there is no aim.

The aim on the screen is smoothed with the existing one-euro filter.

### Calibration solves everything at once

Five targets (centre and near the corners) from each of two places at least 30 cm apart. Each shot uses the steady frames of the last half second before the trigger, so the pull itself does not disturb it. One least-squares fit then finds:

- the screen's position and rotation relative to the webcam,
- the barrel line in the gun,
- corrections to the measured distances, the focal length and the apparent ball size, each held near its starting value.

The screen's place and the barrel line are held near the usual ones too, as strongly as they are known: ten shots by a player who sights 10 mm off do not settle them alone. In simulation this took the error after a step aside from about 12 mm to about 8 mm.

The table shows why both parts matter: without the corrections 3 mm on the ruler costs 25 mm of aim after a step aside, and with one place a player who sights 20 mm off gets errors above 20 cm. A focal length 15% off gave the same result as the right one, so the program starts from a typical 70° view and needs no lens calibration. SciPy does the fitting. It has wheels for Python 3.14.

The player's own sighting is now the largest error, so the target is a small ring with a dot and there is no rush: the player shoots when ready.

The screen's size in millimetres comes from Qt. Without it, `--screen-width` is required, because the fit needs a real length.

### Triggers

**Keyboard.** `evdev` finds the device by USB vendor and product, `5342:3225` unless `--keyboard` names another, and takes it exclusively so that its keys reach no other program. The key is learned: the first key pressed when the program asks becomes the trigger, so any keymap works. The other key, held for two seconds, starts calibration again and brings the window back if it was hidden. Only the chosen device is ever opened for reading.

Permission comes from a udev rule with `uaccess` for that vendor and product. The usual advice, joining the `input` group, would let every program of that user read every keyboard, passwords included. The program prints the rule and the player installs it. It never does so itself.

**Voice.** `Ears` and `BamListener` as they are. The shot goes back to the moment the shout began.

Both deliver "began" times to the same calibration, check and `Shooter`.

### Check in two rounds

The eight check targets of the hand experiment, shot with the aim hidden, then again after a step aside of about 30 cm. The second round is what the hand experiment cannot pass, so it is the one that answers whether the balls are worth it. The report uses the hand experiment's words and units.

### Tests draw their own pictures

A test helper draws lit balls (white centre, coloured ring, blur, noise) for a known gun, webcam and screen. Finder, pose, calibration and the whole program run on these pictures with a fake keyboard, microphone and cursor.

## Risks / Trade-offs

- [Real colour finding is worse than 0.15 px, from uneven light or blur] → At 0.4 px the simulated aim was still 3 / 6 mm still and 4 / 13 mm after moving, with jitter rising from 3 to about 7 mm. The first real test is the finder alone, before the rest is built on it.
- [Skin, clothes or TV light match a ball's colour] → Background picture, roundness and the gun's shape reject them. The README suggests green, blue and magenta, and warns about orange beside skin.
- [Some balls are hidden by hands or by each other] → Stated as no aim, not guessed. The README shows placements, and a fourth ball helps.
- [Webcam delay, about 50 to 100 ms, makes the cursor trail] → Accepted for the experiment. The preview shows the frame rate, so a slow camera setting is visible.
- [Lens distortion near the picture's edges] → Not modelled. The step-aside round shows whether it matters.
- [Taking the keyboard exclusively could leave it silent] → The kernel gives it back when the program's file closes, also after a crash.
- [Refactoring disturbs the hand experiment] → Its tests must pass with their expectations unchanged.

## Migration Plan

None is needed. The experiment is its own project. Removing `experiments/balls/` and the udev rule removes it.

## Open Questions

- Which exposure suits lit and unlit balls. It is an option with a default, set after the first try with real balls.
