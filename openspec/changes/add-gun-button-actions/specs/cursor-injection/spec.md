# Spec Delta

## ADDED Requirements

### Requirement: The right mouse button can be held and released
The cursor backend SHALL be able to press and release the right mouse
button at the cursor's current position without moving it, independently of
the primary button. On Linux it SHALL be the pen's own button, so that it
lands where the cursor is shown, and SHALL press nothing while the pen is
out of proximity. Closing the backend SHALL release it.

#### Scenario: A right click opens what the cursor is on
- **WHEN** the right button is pressed and released with the cursor over a
  window
- **THEN** that window gets a right-button press and release at the
  cursor's position

#### Scenario: Both buttons at once
- **WHEN** the primary button is held, and the right button is pressed and
  released
- **THEN** the primary button stays down throughout

#### Scenario: A right click with nothing aiming
- **WHEN** on Linux the pen has left proximity and the right button is
  requested
- **THEN** no button events are written

#### Scenario: Closing releases the right button
- **WHEN** the backend is closed while the right button is held
- **THEN** the OS observes it released

#### Scenario: Moving on macOS with only the right button held
- **WHEN** on macOS the right button is held and the cursor moves
- **THEN** the move is posted as a right-button drag

### Requirement: Keyboard keys can be held and released
The server SHALL be able to press and release a named keyboard key on
Linux, Windows and macOS, as a real keyboard would, by the key's position
on a US keyboard. Stopping the server SHALL release every key it holds.

#### Scenario: A key reaches the focused window
- **WHEN** the key `space` is pressed and released
- **THEN** the window with the keyboard focus gets that key going down and
  coming up

#### Scenario: Another keyboard layout
- **WHEN** the desktop uses a layout in which the key at US position `r`
  types something else
- **THEN** the key at that position is the one pressed

### Requirement: Every key name works on every platform
The keys that can be named SHALL be the letters `a` to `z`, the digits `0`
to `9`, `f1` to `f12`, `space`, `enter`, `escape`, `tab`, `backspace`,
`insert`, `delete`, `home`, `end`, `page-up`, `page-down`, `up`, `down`,
`left`, `right`, and `left-` or `right-` with `shift`, `ctrl` or `alt`.
Each name SHALL work on Linux, Windows and macOS.

#### Scenario: One settings file on three systems
- **WHEN** a button is set to any key in the list
- **THEN** the server starts on all three platforms and presses the key at
  the same position

### Requirement: A virtual keyboard exists only when it is needed
On Linux the server SHALL create its virtual keyboard only when a button is
set to a key. If it cannot be created, the server SHALL fail to start with
an error naming the cause.

#### Scenario: No button is set to a key
- **WHEN** the server starts with the buttons set to `right-click` and
  `none`
- **THEN** no virtual keyboard appears among the system's input devices

#### Scenario: The keyboard cannot be created
- **WHEN** a button is set to a key and the virtual keyboard cannot be
  opened
- **THEN** the server does not start and says why

### Requirement: Key presses are testable without a real device
Automated tests SHALL be able to replace the keyboard as they replace the
cursor backend, and to check the exact events each platform would be sent.

#### Scenario: The suite runs without a keyboard device
- **WHEN** the default test suite runs on Linux
- **THEN** it checks the key events for all three platforms without opening
  `/dev/uinput` or sending real input

## MODIFIED Requirements

### Requirement: The Linux pen hovers only while something aims
On Linux the cursor device SHALL be a pen that is in proximity only
while something aims. It SHALL enter proximity with the first move after
being out of it, in the same event frame as that move's position, and
SHALL leave proximity when told that nothing is aiming, unless its tip
or its right button is held down, in which case it SHALL stay until both
are released and it is told again.

#### Scenario: Losing the aim takes the pen away
- **WHEN** the pen is hovering with its tip up and the backend is told
  nothing is aiming
- **THEN** the pen leaves proximity, and the next move brings it back at
  that move's position with no further out-and-in pair

#### Scenario: A held tip keeps the pen in proximity
- **WHEN** the backend is told nothing is aiming while the tip is held
  down
- **THEN** the pen stays in proximity, and after the tip is released the
  next such call takes it out

#### Scenario: Closing lifts the pen
- **WHEN** the backend closes while the pen hovers, with or without the
  tip held
- **THEN** a held tip is lifted and the pen leaves proximity

#### Scenario: A held right button keeps the pen in proximity
- **WHEN** the backend is told nothing is aiming while the right button is
  held down
- **THEN** the pen stays in proximity, and after the button is released the
  next such call takes it out
