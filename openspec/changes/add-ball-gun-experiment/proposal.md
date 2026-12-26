# Proposal

## Why

The bare-hand experiment aims with one fingertip, seen as a point in the picture. It says nothing about where the hand is or which way it points, so the aim only holds while the player's head stays still: in simulation a head shift of 5 cm moves the aim by about 15 cm. Several coloured balls fixed to a gun, as on the PlayStation Move, give the webcam the gun's full position and direction. The player can then move about, and has a real trigger to pull.

## What Changes

- A new experiment, `experiments/balls/`, beside the hand experiment. A laptop stands near the TV and its own webcam watches the player.
- The player fixes three or four ping-pong balls of different colours to any gun, measures the distances between them, and writes them in a small file.
- The program learns the balls' colours in the player's room, then follows the balls and works out where the barrel line meets the screen.
- Calibration is done by aiming at targets and pulling the trigger, from two standing places. It also corrects the player's measurements and the unknown camera lens.
- A blind accuracy check, with the same targets and the same kind of report as the hand experiment, plus a second round after a step aside, so the two can be compared.
- Trigger from a 2% Milk two-key keyboard fixed to the gun (press and hold works), or by shouting BAM as in the hand experiment. Another small USB keyboard can be chosen instead.
- The hand experiment's reusable parts (camera opening, microphone wiring, cursor placement) move to a module that both programs import, and its `Shooter` learns to hold the button. What the hand experiment does stays the same.

Nothing changes in Boresight itself, its marker tracking or its packages.

## Capabilities

### New Capabilities

- `ball-gun-tracking`: aiming and shooting with a gun that carries coloured balls, watched by one fixed webcam: describing the gun, learning colours, tracking, calibration, accuracy check, triggers and cursor output.

### Modified Capabilities

None. The hand experiment has no spec, and its behaviour does not change.

## Impact

- New: `experiments/balls/` (its own uv project, tests and README). It uses `boresight` and `boresight-hand` by path, and adds SciPy as a dependency of the experiment only.
- Changed: `experiments/hand/src/boresight_hand/app.py` and `shooter.py`, as above.
- Hardware the player supplies: three or four 40 mm balls (lit from inside works best), and optionally a 2% Milk keyboard on a USB cable.
- System setup the player does by hand: one udev rule that lets their session read that keyboard, and no other.
- Not touched: `src/boresight/`, the root project's dependencies, the published packages and CI.
