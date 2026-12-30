# Design

## Context

See proposal.md for why. What shapes the approach:

- The server's `TriggerHold` (`inject.py`) already shares one button between
  sessions and lets go on disconnect, silence and shutdown. It is tied to
  the backend's `press()` and `release()`.
- `_SessionTriggers` and `TriggerQueue` (`server.py`, `shot.py`) make a shot
  wait for the frame it names, and keep the order.
- Six classes implement or wrap `CursorBackend`: the three platforms, the
  smoothing one, the session's gate and the Pi gun's `LocalCursor`.
  `TriggerHold` holds the platform backend itself, not a wrapper.
- On Linux the cursor is a virtual pen, so a mouse button from another
  virtual device lands at the mouse's own position, not at the aim.
- The server ignores a message type that it does not know, so new messages
  cannot disturb an old server.
- `buttons.c` keeps a table of buttons with one entry and an `action` field.
- Settings are strict: an unknown key inside a known table stops the server.
  Saving from the phone writes only `[tuning]` and `[view]` and keeps every
  other table.

## Goals / Non-Goals

**Goals:**
- One place decides what a button does: the server's settings.
- Reuse the trigger's rules for holding, letting go and aiming.
- A gun that is glued shut needs one firmware update, and never another to
  change a button.

**Non-Goals:**
- Raising the phone page or the Pi gun to the same features.
- Keys by the character they type. Games read positions, not characters.

## Decisions

### 1. The gun sends a button's name, and the server maps it

The message is `{"type":"button","button":"a","state":"down","frame_ms":…}`.
The names are the ones that the case's documentation and wiring use.

- **Why not send the key from the gun:** a change would need setup mode on
  every gun, and anyone with the token could press any key. This way a
  client can press only what the PC's owner has put in the settings.
- **Why not add a field to `trigger`:** an old server ignores unknown fields
  in a trigger, so a side button would fire a shot there.

### 2. Settings are plain names in a `[buttons]` table

```toml
[buttons]
a = "right-click"
b = "r"
```

A validator checks the name against the table of keys, and its error lists
the choices. Names are lower-cased first.

- **Default:** A is `right-click` and B is `none`. A right click is what
  most games use for a second action, while a key pressed by surprise would
  type into whatever window is open.
- **Alternative:** prefixes such as `key:r` and `mouse:right`. They only
  help if a key and a mouse button could share a name, and none do.
- **No live change:** the person changing it is at the PC, and a restart
  takes seconds; guns reconnect by themselves. It can be added later without
  changing the file.

### 3. One table of keys for all platforms

A new `keys.py` maps each name to three codes: Linux event code, Windows
scan code (with its "extended" flag), and macOS key code. All three name a
position on the keyboard. On Windows, scan codes are used rather than
virtual keys because many games read the keyboard at that level.

A test checks that every name has all three codes, that none repeats, and
that the Linux codes match `evdev`'s own names.

### 4. The keyboard is a separate backend

A small `KeyboardBackend` protocol has `press(key)`, `release(key)` and
`close()`, with one class per platform beside its cursor backend and a fake
for tests. It is created only when a button is set to a key.

- **Why separate:** the pen must not have keyboard keys, or udev and
  libinput would class the device differently. A separate protocol also
  leaves the wrappers of `CursorBackend` alone.
- **On Linux** the device declares every key in the table and the rest of
  the first 31 key codes, so udev classes it as a keyboard.
- **On Windows** it uses the `KEYBDINPUT` structure that is already defined,
  and on macOS `CGEventCreateKeyboardEvent`. The Accessibility permission
  that the server already asks for covers it.

### 5. The right button is the pen's second button on Linux

The three platform backends get `press_right()` and `release_right()`. On
Linux they write `BTN_STYLUS2`, a new capability of the pen.

- `BTN_STYLUS2` is a right click under X11, XWayland and KDE, and
  `BTN_STYLUS` a middle click
  ([KDE bug 475704](https://bugs.kde.org/show_bug.cgi?id=475704),
  [mutter issue 2225](https://gitlab.gnome.org/GNOME/mutter/-/issues/2225)).
- GTK had them the other way round on Wayland
  ([GTK merge request 6168](https://gitlab.gnome.org/GNOME/gtk/-/merge_requests/6168)).
- **Alternative:** `BTN_RIGHT` on the existing `boresight-trigger` mouse.
  Every program agrees on its meaning, but under Wayland it lands at the
  mouse's position, not at the aim, which is why the trigger left it.

`idle()` keeps the pen in place while either button is down. The pen's
existing lock covers the new state.

On macOS the mouse event call always says "left button" today, so it gets
the button as a parameter. A move with the primary button down stays a left
drag; with only the right one down it is a right drag.

### 6. One hold per action, owned by a session's button

`TriggerHold`'s bookkeeping moves to a class that takes the two functions to
call. The primary button, the right button and each key in use have one
each. For side buttons the owner is the pair of session and button, so two
buttons of one gun set to the same key do not release each other.

`none` has a hold too, one that calls nothing. That is what makes counting,
repeated `down`s and disconnects work the same for it.

The places that release the trigger's hold today (session end, the 2-second
watchdog, shutdown) release all of a session's holds.

### 7. Right clicks go through the shot queue, keys do not

`TriggerAction` gets the button it is for, and right clicks join the
session's queue with their `frame_ms`. They then keep their order with the
trigger, and fire at the frame's aim. The cursor is moved to that aim only
if neither mouse button is down.

A key has no position, so it is pressed at once and does not claim the
cursor.

### 8. Firmware: three table entries and one shared send function

- `buttons.c` gets entries `a` and `b`, with pins from
  `BORESIGHT_BUTTON_A_GPIO` (14) and `BORESIGHT_BUTTON_B_GPIO` (15). −1
  leaves one out, for a gun that uses those pins for something else.
- The `action` field becomes the wire name, with none for the trigger.
- `link_send_trigger_down` becomes one function for all buttons, so naming
  the last frame stays under the same lock as the frame send.
- `bp_button_gpio_allowed` adds 15. Pins 0, 2 and 12 stay refused.
- The trigger's messages do not change by a byte.

### 9. Press counts are the wiring test

The stats message and `GET /sessions` get `buttons: {"a": n, "b": n}`. The
case's assembly steps now have nothing but a multimeter for these two
switches. With the counts, the dry run before gluing can check them too,
whatever they are set to.

## Risks / Trade-offs

- **A GTK program may take the right click as a middle click on Wayland.** →
  The documentation says so. A key or X11 mode of the program avoids it, and
  games mostly run through XWayland.
- **The right click does nothing when the gun points off the screen.** On
  Linux the pen is gone then, by an existing rule. Games that reload with
  the right button off-screen need a key instead. → Documented beside the
  setting.
- **A quick tap may be too short for a game that polls the keyboard**, if
  the network delivers `down` and `up` together. → Not handled now. The
  bench test looks for it, and a minimum press time can be added without
  changing messages or settings.
- **Keys go to whichever window has the focus**, a terminal included. → The
  default sets no key.
- **The key's letter differs on other keyboard layouts.** → The documentation
  says that names are positions on a US keyboard.
- **Windows and macOS are tested only against fakes**, as the cursor is.
- **Someone holding button B at power-on** loses the chip's boot messages on
  the serial log for that start. → Harmless, and in the case's notes.
- **A gun on old firmware looks as if its side buttons were broken.** → The
  firmware's version goes up, and the documentation says which one is needed.

## Migration Plan

1. Update the PC's server. Old guns go on as before.
2. Update each gun over Wi-Fi from its setup page. Stored settings stay.
3. Set `[buttons]` if the default does not suit, and restart the server.

To go back, install the old firmware from the setup page. The `[buttons]`
table can stay: an older server ignores tables that it does not know.
