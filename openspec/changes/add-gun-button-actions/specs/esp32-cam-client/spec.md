# Spec Delta

## ADDED Requirements

### Requirement: Side buttons are reported while they are pressed
The firmware SHALL send one `button` message with `down` when a debounced
side button goes down and one with `up` when it comes back up, naming the
button `a` or `b`. A `down` SHALL name the last frame sent on the
connection, as the trigger's does. Presses while disconnected, and releases
after a reconnect, SHALL be handled as the trigger's are.

#### Scenario: Press and release
- **WHEN** side button A is pressed, held for a second and released while
  connected, with contact bounce on both edges
- **THEN** exactly one `down` and then one `up` are sent, both naming `a`

#### Scenario: A press while disconnected is not replayed
- **WHEN** a side button is pressed while the socket is down, the
  connection is re-established, and the button is then released
- **THEN** no message is sent for that press

#### Scenario: Buttons overlap
- **WHEN** the trigger is held and side button B is pressed and released
- **THEN** B's `down` and `up` are sent, and the trigger's `up` is sent only
  when the trigger is released

### Requirement: Side buttons do not open setup mode
Only the trigger held from power-on SHALL open setup mode.

#### Scenario: A side button held at power-on for 5 seconds
- **WHEN** a configured board is powered on with a side button held for 5
  seconds
- **THEN** it starts streaming and does not enter setup mode

### Requirement: GPIO15 takes a button
The firmware SHALL accept a button on GPIO15, although it is a boot strap:
held low at power-on it only silences the chip's own boot messages.

#### Scenario: A side button held at power-on
- **WHEN** the board is powered on with the button on GPIO15 held, then let
  go
- **THEN** the board starts normally and sends nothing for that press

## MODIFIED Requirements

### Requirement: Buttons are configurable
The firmware SHALL let each connected push button be configured with its
GPIO, or left out, SHALL wire buttons active-low using the
chip's internal pull-up so a button needs only two wires to ground, and
SHALL reject at startup a configuration that assigns a button to a GPIO
the board uses for the camera, PSRAM, serial console, or a boot-strapping
function, except GPIO15.

#### Scenario: A button on a free GPIO is accepted
- **WHEN** the trigger is configured on a GPIO the board leaves free
- **THEN** the device starts and the button works with no external
  resistor

#### Scenario: A button on a reserved GPIO is refused
- **WHEN** a button is configured on a GPIO the camera or boot
  strapping uses
- **THEN** the device reports the invalid pin on its serial log and
  status indicator and does not start streaming

#### Scenario: Two buttons on one GPIO are refused
- **WHEN** two buttons are configured on the same GPIO
- **THEN** the device reports both on its serial log and does not start
  streaming

#### Scenario: The small gun's buttons need no configuration
- **WHEN** a firmware with its default configuration runs on a board with
  the trigger on GPIO13 and side buttons on GPIO14 and GPIO15
- **THEN** all three buttons work

#### Scenario: A board without side buttons
- **WHEN** a firmware with its default configuration runs on a board with
  only the trigger wired
- **THEN** no side button is ever reported as pressed
