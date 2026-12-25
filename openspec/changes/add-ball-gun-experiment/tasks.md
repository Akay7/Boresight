# Tasks

## 1. Share the hand experiment's parts

- [x] 1.1 Move `NoCursor`, `Ears`, `Worker`, `find_camera`, `open_camera` and `show_on` from `boresight_hand/app.py` to `boresight_hand/desktop.py`. Verify the hand tests pass with only import paths changed.
- [x] 1.2 Add `press(now)` and `release()` to `Shooter`: the button follows the aim while held and is released when the aim is lost or on `close()`. Verify with new tests for hold, lost aim, `fire` during a hold and close, and the old `Shooter` tests unchanged.

## 2. Project and gun description

- [x] 2.1 Create `experiments/balls/` (`pyproject.toml`, package `boresight_balls`, command `boresight-balls`, path dependencies on `boresight` and `boresight-hand`, SciPy). Verify `uv sync` and `uv run boresight-balls --help` work there.
- [x] 2.2 Read and check the gun description (TOML) and turn distances into ball positions, both mirror images for four balls. Verify with tests for a good gun, two balls, balls in one line, impossible distances and an unknown colour name, each with its message.
- [x] 2.3 Start the README: choosing, lighting and placing balls, what to measure, and an example `gun.toml`. Verify a test loads the example file.

## 3. Finding the balls

- [x] 3.1 Write the test helper that draws lit and unlit balls for a known gun, webcam and screen. Verify a test that the drawn centres match the projected ones.
- [x] 3.2 Hold exposure, gain, white balance and frame rate fixed through V4L2 and restore them at the end. Verify with a fake device: restored after normal end and after an error, unsupported control reported and skipped. Then verify on the real webcam that the values before and after a run are equal.
- [x] 3.3 Learn the colours from a background picture and pictures with the gun. Verify with drawn pictures: balls named, same-coloured objects in the room ignored, colours too close refused, missing ball named.
- [x] 3.4 Follow the balls from frame to frame and fit centre and radius. Verify on drawn pictures with noise and blur that centres are typically within 0.4 px (for unlit balls relative to each other, as light from above shifts them all by about 0.7 px), that a lost ball is found again, and that a 1080p frame takes under 15 ms.
- [x] 3.5 Add `--show-balls`: learn the colours, then show the preview with each ball's name, frame rate and centre jitter. Describe it in the README as the first thing to try. Verify it runs offscreen on a drawn video.

## 4. Pose and calibration

- [ ] 4.1 Work out the gun's pose from the balls, with sizes as a weak hint, choosing among candidates and rejecting poses that do not fit. Verify with tests up to 40° off axis, a false candidate, one of four balls hidden, and one of three hidden giving no pose.
- [ ] 4.2 Fit screen, barrel line, distances, focal length and ball size together from the shots of two places. Verify with a simulated player: ruler 3 mm off, focal length 15% off and ball size 8% off give a median error under 10 mm still and under 15 mm after a 30 cm step.
- [ ] 4.3 Refuse bad calibrations. Verify with tests: second place too close, shots that do not agree, and a distance far from the measured one named with both values.
- [ ] 4.4 Write the session: targets from two places, then the blind check in two rounds, then free aim. A shot counts only with a steady aim and otherwise says why. Verify with a simulated player through all phases, and that the report has both rounds in the hand experiment's terms.

## 5. Triggers

- [ ] 5.1 Read the trigger keyboard with `evdev`: find it by vendor and product, take it exclusively, learn the trigger key, report press, release and a two-second hold of the other key. Verify with a fake device, including unplugging with the key down and plugging in again.
- [ ] 5.2 When the keyboard may not be read, stop with the udev rule for its vendor and product. Document the rule in the README, with why not to join the `input` group. Verify a test for the message, and `udevadm verify` on the documented rule.
- [ ] 5.3 Connect the voice trigger through `Ears`, alone or with the keyboard. Verify a shout during a hold changes nothing, and that a shot uses the aim from when the shout began.

## 6. The program

- [ ] 6.1 Build the window: colour learning, calibration, check, report, free aim with shots drawn, and what is wrong when there is no aim. Verify offscreen on a drawn video with a fake trigger, with screenshots of each phase looked at.
- [ ] 6.2 Add `--play`: hide the window after calibration, move the real cursor on the chosen screen, bring the window back on recalibration. Verify with a fake cursor that press, hold and release arrive, and that the button is up after a lost aim, Ctrl+C and an error.
- [ ] 6.3 Finish the README: running it, options, triggers, what the report means, known limits. Verify every command in it runs as written, up to the point where hardware is needed.

## 7. Whole-experiment checks

- [ ] 7.1 Run the tests of `experiments/balls`, `experiments/hand` and Boresight, and `ruff check` and `ruff format --check`. Verify all pass, and that nothing under `src/boresight/` or in the root `pyproject.toml` changed.
- [ ] 7.2 With the player's real balls and webcam, run `--show-balls` and set the default exposure from it. Verify all balls stay found for a minute while the TV shows a bright, changing picture, and note the centre jitter in the README.
- [ ] 7.3 With the real gun and TV, run calibration and both check rounds, by keyboard and by voice. Verify the README records the results beside the hand experiment's.
