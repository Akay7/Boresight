# Proposal

## Why

The small gun has two side buttons that do nothing: the firmware does not
read them, it refuses one of their pins, and the server can press only the
left mouse button. Games need more than one button (reload, start, coin,
second fire), and which one differs per game, so the choice has to be easy
to change without touching a gun that is glued shut.

## What Changes

- The ESP32-CAM firmware reads two side buttons, A (GPIO14) and B
  (GPIO15), and tells the server when each goes down and up. It reports
  only which button it was, never what the button should do.
- The firmware accepts GPIO15 as a button pin. It refuses it today.
- The server's settings file gets a `[buttons]` table that says what each
  button does: `right-click`, a keyboard key such as `r`, `space`, `f1` or
  `left-shift`, or `none`. `--button-a` and `--button-b` override it for
  one run. Unset, A is `right-click` and B is `none`.
- The server holds the right mouse button or the key for as long as the
  gun's button is held, and lets go if the gun disconnects or goes silent.
- The server can press the right mouse button and keyboard keys on Linux,
  Windows and macOS.
- The number of presses of each button is shown with the session's other
  counts, also for a button set to `none`, so a builder can test the
  wiring before gluing the gun.
- The documentation covers the setting, and no longer says that the side
  buttons do nothing.

Nothing breaks: an old gun with a new server, and a new gun with an old
server, both work as today, with side buttons that do nothing.

Not included:
- changing the buttons while the server runs, or from the phone page: a
  change needs a server restart;
- key combinations, macros, and other mouse buttons;
- different settings for two guns on one server;
- side buttons on the phone page and on the Raspberry Pi gun.

## Capabilities

### New Capabilities
- `gun-buttons`: what the server does with a gun's extra buttons: the
  messages it takes, the action each button is given, holding and letting
  go, and the count of presses.

### Modified Capabilities
- `cursor-injection`: the right mouse button and keyboard keys can be
  pressed and held; the Linux pen also stays while the right button is
  held.
- `runtime-settings`: the settings file holds a `buttons` table.
- `esp32-cam-client`: the side buttons are read and reported, GPIO15 is
  allowed, and a button's action is no longer the firmware's business.
- `esp32-cam-emulation`: the console can operate the side buttons.

## Impact

- **Server:** `src/boresight/inject.py`, `inject_win32.py`,
  `inject_darwin.py`, `settings.py`, `server.py`, `shot.py`, `stream.py`,
  and a new table of key names.
- **Firmware:** `buttons.c`, `link.c`, `console.c`, `Kconfig.projbuild` and
  the `boresight_proto` component. Guns need one update, over Wi-Fi from
  the setup page.
- **On Linux** the server makes one more virtual device, a keyboard, but
  only when a button is set to a key. It needs no new permission.
- **Docs:** the main README, the firmware's README, and the case's README
  and parts list notes.
- **No new dependencies.**
- **Other changes:** `add-small-kids-gun` lists this work as its follow-up.
  Its specification needs no edit: it says that the buttons do nothing
  "until the firmware gives them actions".
