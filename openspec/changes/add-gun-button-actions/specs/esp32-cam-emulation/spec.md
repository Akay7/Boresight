# Spec Delta

## MODIFIED Requirements

### Requirement: Buttons can be operated from the emulator console
The emulator build SHALL accept commands on its serial console that set a
button's level to pressed or released, and SHALL feed that level through the
same debouncing, press/release and send logic the GPIO level feeds on a
board. Only reading the pin is replaced. A command SHALL act on the trigger
unless it names a side button.

#### Scenario: A console press and release hold and release the trigger
- **WHEN** `press` is entered on the console, and `release` some time later
- **THEN** the server holds its button from the press until the release

#### Scenario: A console press while disconnected is not replayed
- **WHEN** `press` and `release` are entered while the device is not
  connected, and the connection is later re-established
- **THEN** the server receives no trigger for them

#### Scenario: A side button is operated from the console
- **WHEN** `press a` is entered on the console, and `release a` some time
  later
- **THEN** the server holds button A's action from the press until the
  release, and the trigger is not pressed
