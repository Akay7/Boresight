# Tasks

## 1. Names and settings

- [x] 1.1 Add `src/boresight/keys.py` with every key name in the specification and its Linux, Windows and macOS codes. Verify with tests that each name has all three, that none repeats on a platform, and that the Linux codes equal `evdev`'s for the same key.
- [x] 1.2 Add the `[buttons]` table to the settings with `a` and `b`, their defaults, and `--button-a` and `--button-b`. Verify with tests: values from the file, from a flag over the file, unset, in capitals, a misspelled name refused with the file, the button, the value and the choices, and a save from the phone that keeps the table.
- [x] 1.3 Describe the table in the README's "The settings file": the choices, the defaults, that names are US positions, that a restart is needed, and that a right click needs the gun on the screen while a key does not. Verify that the README's example file loads as settings.

## 2. Pressing the right button and keys

- [x] 2.1 Linux: add the right button to the pen as `BTN_STYLUS2`, and keep the pen in proximity while it is held. Verify with the recording device in `test_inject_uinput.py`: press, release, both buttons at once, out of proximity, `idle()` while held, and close.
- [x] 2.2 Linux: add the virtual keyboard as a backend of its own, with a fake. Verify with the same recording device: a press and release, all keys declared, close releasing held keys, and a clear error when it cannot be opened.
- [x] 2.3 Windows: add the right button and keys by scan code. Verify the exact input records against the recording API, with an extended key such as `up` among them.
- [x] 2.4 macOS: add the right button, right drags and keys. Verify the exact events against the recording API: a left drag while both buttons are held, and close releasing everything.
- [ ] 2.5 On the KDE desktop, press the right button through the real pen over a native window and over an XWayland window, and one key into a text editor. Verify that a context menu opens at the cursor in both windows, that the key types once, and that `libinput list-devices` or `udevadm` shows the new device as a keyboard. Ask the user before running it: it sends real input to their desktop.

## 3. What the server does with a button

- [x] 3.1 Split the bookkeeping out of `TriggerHold` into one hold per action, with no change to the trigger. Verify that the existing hold, ownership and shot tests pass unchanged.
- [x] 3.2 Take `button` messages and carry out the action: right clicks through the shot queue, keys at once, `none` counted only. Verify with server tests for every scenario of `gun-buttons` on messages, holding, sharing, aim, order, ownership and zeroing.
- [x] 3.3 Release a session's side buttons when it ends, goes silent for 2 seconds, or the server stops. Verify a test for each, for a key and for the right button.
- [x] 3.4 Count presses per button in the stats message and `GET /sessions`, and log each button's action at startup. Verify with tests, and that the phone page's existing tests pass with the new field.
- [x] 3.5 Create the keyboard only when a button is set to a key. Verify with a test that the default settings open none, and that one is closed with the server.
- [x] 3.6 Document the `button` message in the README's "Wire protocol" and the counts in "Telemetry". Verify that the documented message is the one a server test sends.

## 4. Firmware

- [x] 4.1 In `boresight_proto`, allow GPIO15 and add the `button` messages, with and without a frame. Verify with the host tests: exact bytes, a buffer that is too small, a bad timestamp, and that pins 0, 2 and 12 stay refused and the trigger's messages are unchanged.
- [x] 4.2 Read side buttons A and B in `buttons.c`, with their pins in `menuconfig` and −1 to leave one out, and send them through `link.c`. Verify that the device and emulator images build with no new warnings.
- [x] 4.3 Let the emulator's console take `press a`, `release b` and `click a`, with the bare commands still on the trigger. Verify with the end-to-end suite: a side button's press and release reach the server, one pressed while disconnected is not replayed, and one held together with the trigger leaves it held.
- [x] 4.4 Raise the firmware's version, so that the server's log tells a gun with side buttons from one without. Verify the version in the `hello` seen by the end-to-end suite.
- [x] 4.5 Update the main README's wiring table and pin notes, the quick start, and the firmware's README and `menuconfig` help. Verify that no text still says that GPIO14 has no action or that only 13 and 14 are allowed.

## 5. The small gun's instructions

- [x] 5.1 Replace the note that the side buttons do nothing in the case's README and in `small/output.py` with what they do, where that is set, and the firmware version they need. Verify that `test_docs.py` still finds the two equal.
- [x] 5.2 Add the press counts to the assembly steps' dry run before gluing, in the README and in `buildability/plans/small.py`, and correct "Nothing else tests the two side buttons". Verify with the case's docs and buildability tests, and a clean `check --small`.

## 6. Whole system

- [x] 6.1 Run the full Python suite, the firmware's host tests and the end-to-end suite. Verify that all pass, and `openspec validate add-gun-button-actions --strict` reports nothing new.
- [ ] 6.2 On the user's board, with this firmware and a wire or switch from IO14 and IO15 to GND: a right click at the aim, a held key, quick taps of a key in a game or emulator, a start with IO15 held to GND, and a disconnect while a key is held. Verify that each does what the specification says, and write what was seen in the README.

## Workflow follow-up

- Publish a firmware release with side buttons, so the flashing page offers it.
- Archive after `add-small-kids-gun`, whose specification mentions this work.
