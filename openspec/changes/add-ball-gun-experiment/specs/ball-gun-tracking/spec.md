# Spec Delta

## Purpose

Lets a player aim and shoot at a TV with any gun that carries a few coloured balls, watched by one fixed webcam such as a laptop's. It is an experiment beside the marker-based tracking, not a replacement for it.

## ADDED Requirements

### Requirement: The gun is described by its balls
The program SHALL read a gun description that gives the ball diameter, the colour name of each of three or four balls, which ball is nearest the muzzle, and the distance between every pair of balls. It SHALL refuse a description it cannot aim with, and say what to change.

#### Scenario: Usable gun
- **WHEN** the description has three balls, one at the muzzle and two further back on either side, with all three distances
- **THEN** the program accepts it

#### Scenario: Too few balls
- **WHEN** the description has two balls
- **THEN** the program stops and says that at least three are needed

#### Scenario: Balls in one line
- **WHEN** the distances put all the balls on or close to one straight line
- **THEN** the program stops and says to move a ball out to the side

#### Scenario: Impossible distances
- **WHEN** no arrangement of balls can have the distances given
- **THEN** the program stops and names the distances to measure again

### Requirement: Colours are learned in the player's room
The program SHALL learn each ball's colour from the webcam before calibration, by comparing a picture without the gun to pictures with it. It SHALL match the balls it finds to the colour names in the gun description.

#### Scenario: Balls learned
- **WHEN** the player leaves the gun out of view for the first picture and then holds it up with every ball visible
- **THEN** the program marks and names each ball in the preview and goes on to calibration

#### Scenario: Coloured things in the room
- **WHEN** the room behind the player holds objects of the same colours as the balls
- **THEN** those objects are not learned as balls

#### Scenario: Colours too close
- **WHEN** two balls look too much alike to the webcam to be told apart
- **THEN** the program names both and asks for another colour, and does not go on

#### Scenario: Ball not found
- **WHEN** a ball in the description cannot be found
- **THEN** the program names the missing ball and keeps trying

### Requirement: The webcam's picture stays constant
The program SHALL hold the webcam's exposure, gain and white balance fixed while it runs, so that a change of picture on the TV does not change the balls' colours. It SHALL put the previous settings back when it ends.

#### Scenario: Settings restored
- **WHEN** the program ends normally, with Ctrl+C or with an error
- **THEN** the webcam has the settings it had before

#### Scenario: Settings not supported
- **WHEN** the webcam does not let a setting be fixed
- **THEN** the program says which one and continues

### Requirement: The aim follows the barrel
The program SHALL work out the gun's position and direction from the balls in each camera picture, and SHALL aim where the barrel line meets the screen, wherever the player stands in view.

#### Scenario: Player moves
- **WHEN** the player steps 30 cm to the side after calibration and aims at the same spot
- **THEN** the aim stays at that spot, within the accuracy the check reports

#### Scenario: Barrel points past the screen
- **WHEN** the barrel line misses the screen
- **THEN** the cursor waits at the nearest edge of the screen

### Requirement: No aim is invented
The program SHALL give an aim only when at least three balls are seen and their positions fit the gun. Otherwise it SHALL report no aim.

#### Scenario: Hidden ball on a three-ball gun
- **WHEN** a hand covers one of three balls for longer than a moment
- **THEN** there is no aim, the window names the hidden ball, and a pull of the trigger does not shoot

#### Scenario: Hidden ball on a four-ball gun
- **WHEN** one of four balls is covered
- **THEN** the aim continues from the other three

#### Scenario: Wrong object
- **WHEN** something of a ball's colour is taken for a ball and does not fit the gun's shape
- **THEN** that picture gives no aim from it

### Requirement: Calibration by shooting at targets
The program SHALL calibrate by showing one target at a time, which the player aims at and shoots, from two standing places. It SHALL ask the player to move between the two.

#### Scenario: Calibration completed
- **WHEN** the player has shot every target from both places
- **THEN** the program can aim

#### Scenario: Shot without an aim
- **WHEN** the player shoots while a ball is hidden or the gun is moving fast
- **THEN** the shot is not counted, and the program says why and keeps the same target

#### Scenario: Player did not move
- **WHEN** the second place is too close to the first
- **THEN** the program asks the player to move further before it goes on

#### Scenario: Shots do not agree
- **WHEN** the shots cannot be explained by one gun and one screen
- **THEN** the program says so and starts the calibration again, and does not play with a bad result

### Requirement: Calibration corrects the measurements
Calibration SHALL correct small errors in the measured distances and the unknown focal length of the webcam, and SHALL say when a corrected distance is far from the measured one.

#### Scenario: Ruler a little off
- **WHEN** the distances in the description are 3 mm off and the focal length is not known
- **THEN** the aim after calibration is about as good as with exact measurements

#### Scenario: Wrong distance
- **WHEN** calibration needs a distance much different from the one written down
- **THEN** the program names the pair of balls and both distances

### Requirement: The aim is measured blind
Outside of play, the program SHALL measure its aim after calibration with the aim hidden, once from where the player stands and once after a step aside. It SHALL report the usual error, the worst error and the jitter for each round.

#### Scenario: Report
- **WHEN** the player has shot the check targets of both rounds
- **THEN** the program shows and prints the results of both, in millimetres and in the same terms as the hand experiment

#### Scenario: Screen size unknown
- **WHEN** the screen does not report its size and the player has not given its width
- **THEN** the program stops before calibration and asks for the width

### Requirement: Trigger from a small USB keyboard
The program SHALL take shots from a USB keyboard on the gun, by default a 2% Milk, and SHALL let the player choose another device and key. While it runs, that keyboard SHALL NOT type into other programs, and no other keyboard SHALL be read.

#### Scenario: Press and hold
- **WHEN** the player presses the trigger key and keeps it down
- **THEN** the button goes down where the gun was aimed and stays down, following the aim, until the key is released

#### Scenario: Key pressed during a game
- **WHEN** the game has the focus and the trigger key is pressed
- **THEN** the game receives a mouse button and no letter

#### Scenario: Second key
- **WHEN** the player holds the keyboard's other key for two seconds
- **THEN** the calibration starts again

#### Scenario: No permission
- **WHEN** the keyboard is connected but the player's session may not read it
- **THEN** the program stops and shows the exact rule to install for that keyboard

#### Scenario: Keyboard unplugged
- **WHEN** the keyboard disappears while its key is down
- **THEN** the button is released, and the program says that the trigger is gone and picks it up when it returns

### Requirement: Trigger by voice
The program SHALL also take shots from the word BAM, learned from the player as in the hand experiment, alone or together with the keyboard. A shout SHALL shoot where the gun was aimed when the shout began.

#### Scenario: Voice only
- **WHEN** the player has no keyboard and starts the program with the voice trigger
- **THEN** calibration, check and play all work by shouting

#### Scenario: Both triggers
- **WHEN** both triggers are on
- **THEN** either one shoots, and a shout while the key is held changes nothing

### Requirement: Play moves the real cursor
In play mode the program SHALL hide its window after calibration and move the real cursor on the chosen screen. When it ends, for any reason, it SHALL leave no mouse button down.

#### Scenario: Aim lost with the button down
- **WHEN** the balls go out of view while the trigger key is held
- **THEN** the button is released, and the key has to be pressed again to shoot

#### Scenario: Program ends
- **WHEN** the program ends while the trigger key is held
- **THEN** the button is released and the keyboard types normally again

### Requirement: The hand experiment is unchanged
The hand experiment SHALL keep its commands, options and behaviour when parts of it are shared with this one.

#### Scenario: Hand experiment still works
- **WHEN** the hand experiment's own tests run after the change
- **THEN** they pass without any change to what they expect
