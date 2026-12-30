# Spec Delta

## Purpose

Lets a gun's extra buttons, beside its trigger, press the right mouse
button or a keyboard key on the PC, with the choice kept in the server's
settings, and never leaves anything stuck down.

## ADDED Requirements

### Requirement: A gun reports its extra buttons by name
The server SHALL treat `{"type": "button", "button": <name>, "state":
"down"}` on the frame WebSocket as that button going down and the same
with `"up"` as it coming up, where the name is `a` or `b`. A message with
another name or state SHALL be ignored and the session SHALL continue.

#### Scenario: A button goes down and up
- **WHEN** button A's action is the key `r` and a client sends `a` `down`,
  then `a` `up`
- **THEN** the key `r` is pressed once and then released once

#### Scenario: An unknown button or state is ignored
- **WHEN** a client sends a button message naming `c`, or the state
  `sideways`, or with either missing
- **THEN** nothing is pressed or released, and the session continues

### Requirement: The server decides what a button does
Each button's action SHALL come from the server's settings alone. A
message SHALL NOT be able to name a key or an action, so a client can
press only what the settings allow.

#### Scenario: A client cannot choose the key
- **WHEN** button A's action is the key `r` and a client sends `a` `down`
  with an extra field naming another key
- **THEN** the key `r` is pressed and no other

#### Scenario: A button set to nothing presses nothing
- **WHEN** button B's action is `none` and a client sends `b` `down` and
  `up`
- **THEN** no mouse button or key is pressed or released

### Requirement: An action is held while its button is held
The server SHALL hold the action from the `down` until the `up`. A `down`
for a button that is already down, or an `up` for one that is not, SHALL
have no effect.

#### Scenario: Holding a key
- **WHEN** a client sends `a` `down`, streams frames for 5 seconds, then
  sends `a` `up`
- **THEN** the key stays down for the whole 5 seconds

#### Scenario: A repeated down does not press twice
- **WHEN** a client sends `a` `down` twice without an `up` between them
- **THEN** the action is pressed once

#### Scenario: Two buttons work together
- **WHEN** the trigger, button A and button B are all held
- **THEN** all three actions are down at the same time, and each is
  released only by its own `up`

### Requirement: Buttons with the same action share it
An action SHALL be down while at least one button of any session holds it,
and SHALL be released when the last of them lets go.

#### Scenario: Two guns press the same key
- **WHEN** two sessions hold a button whose action is the key `r`, and one
  of them lets go
- **THEN** the key stays down until the other lets go too

### Requirement: Nothing stays down after its gun is gone
The server SHALL release every action a session holds when the session
ends, when no message of any kind has arrived from it for 2 seconds, and
when the server stops.

#### Scenario: The gun disconnects with a key down
- **WHEN** a session holds a key and its connection ends
- **THEN** the key is released

#### Scenario: The gun goes silent with a key down
- **WHEN** a session holds a key and sends nothing for 2 seconds while
  staying connected
- **THEN** the key is released

#### Scenario: The server stops with a key down
- **WHEN** the server is stopped while a key is held
- **THEN** the key is released

### Requirement: A right click lands where the gun aimed
A `down` MAY carry `frame_ms`, as a trigger's may. For a button whose
action is the right click, the server SHALL press at the aim point of the
frame it names, under the same rules and time limits as a trigger, and
SHALL carry out a session's triggers and right clicks in the order they
were sent.

#### Scenario: A right click during a fast swing
- **WHEN** the smoothed cursor trails the aim and a client sends a right
  click's `down` naming the latest frame
- **THEN** the right button goes down at that frame's unsmoothed aim point

#### Scenario: The cursor does not jump during a drag
- **WHEN** the primary button is held and a right click's `down` arrives
- **THEN** the right button is pressed where the cursor is, without moving
  it

### Requirement: A right click takes the cursor and a key does not
A session that presses the right click SHALL become the owner of the
cursor before the press, as with the trigger. A key press SHALL NOT change
the owner, move the cursor or wait for a frame.

#### Scenario: A right click takes over
- **WHEN** session A owns the cursor and session B presses a button whose
  action is the right click
- **THEN** B owns the cursor and the press is carried out for B

#### Scenario: A key press leaves the cursor alone
- **WHEN** session A owns the cursor and session B presses a button whose
  action is a key
- **THEN** the key is pressed at once and A still owns the cursor

#### Scenario: A key works while the gun points away from the screen
- **WHEN** a session sees no markers and presses a button whose action is a
  key
- **THEN** the key is pressed

### Requirement: Buttons press nothing while their session is zeroing
While a session is zeroing, a `down` from it SHALL press nothing, and an
`up` SHALL still release what was already held.

#### Scenario: A side button during zeroing
- **WHEN** a session that is zeroing sends `a` `down`
- **THEN** no action is pressed

### Requirement: Button presses are counted
The server SHALL count each session's presses per button, for every `down`
that starts a hold, whatever the button's action, `none` included. The
counts SHALL be in every stats message and in the list of sessions.

#### Scenario: Testing the wiring of a button with no action
- **WHEN** button B's action is `none` and it is pressed and released three
  times
- **THEN** the session's count for `b` is 3 and nothing was pressed on the
  PC

### Requirement: The actions in effect are shown at startup
The server SHALL write each button's action to its log when it starts.

#### Scenario: Checking the settings
- **WHEN** the server starts with button A set to `right-click` and B to
  `space`
- **THEN** its log names both buttons with their actions
