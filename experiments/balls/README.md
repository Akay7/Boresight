# Coloured-ball gun experiment

Aim at a TV with any gun that carries a few coloured table tennis balls,
seen by a laptop's own webcam: no markers, and no camera on the gun. Like
the [bare-hand experiment](../hand/README.md) it is an alternative to the
marker stack, not a replacement for it.

Unlike a fingertip, the balls show where the gun is and which way it points,
so you can move about while you play.

**Nobody has played with it yet.** It works on drawn pictures and with a
simulated player. Start with [how well the balls are
found](#see-how-well-the-balls-are-found): everything else depends on how
well your webcam sees them in your room.

## The gun

- **Three balls of different colours**, or four. With four, the aim will
  survive a hand covering one of them.
- **One at the muzzle, the others further back and out to the sides**, at
  least 8 cm behind it; 20 cm is better. Two balls, or balls side by side,
  cannot show where the gun points.
- **Fixed firmly.** A ball that wobbles moves the aim.
- **Lit from inside**, if you can: a white ball with a small coloured LED in
  it. The webcam can then use short exposures, which stop the blur of a
  moving gun and keep the TV's light out of the colours. See [lighting the
  balls](#lighting-the-balls).
- Painted balls work too, in a bright room.
- **Green, blue and magenta** are far apart and unlike skin. Orange is close
  to skin. Do not wear the colour of a ball.

Copy [gun.toml](gun.toml) and change it to your gun: the colours, which ball
is at the muzzle, and the distances between the centres of every two balls.
The easy way to measure is from the left edge of one ball to the left edge
of the other. A few millimetres off do not matter.

### Lighting the balls

Use plain white 40 mm balls. Drill a small hole in each, push the LED in, and
glue the ball to the gun with the hole facing away from the webcam. Drill, do
not melt: old celluloid balls burn very easily.

**Ordinary LEDs** are the simplest: 5 mm, one colour for each ball, and a
resistor in series with each LED. Diffused ones light the ball more evenly;
a clear one can be sanded.

    battery + ---[ resistor ]---|>|--- battery -
                                LED, long leg towards +

For about 10 mA:

| LED           | 3 AA batteries (4.5 V) | USB (5 V) |
| ------------- | ---------------------- | --------- |
| green or blue | 150 Ω                  | 220 Ω     |
| red           | 270 Ω                  | 330 Ω     |

Magenta is red and blue together: a common-cathode RGB LED with its green leg
left unconnected, and a resistor each for red and blue. For less light use a
larger resistor, not a dimmer, which makes the LED flicker. Many USB power
banks switch off when so little current is drawn.

**WS2812 (NeoPixel) LEDs** make every colour with one kind of LED, but need a
microcontroller such as an ESP32 or an Arduino. They limit their own current,
so they need no resistor in series with the power:

    battery + (4.5 V) ---+--- 5V  of every LED
                         +--- 5V  of the microcontroller
    battery - -----------+--- GND of every LED
                         +--- GND of the microcontroller
    data pin ---[ 330 Ω ]--- DIN, first LED, DOUT --- DIN, second LED, ...

- Put 100 nF between 5V and GND beside each LED, unless the strip or module
  has it already, and 100 µF or more at the battery.
- Disconnect the battery before plugging the microcontroller into USB, for
  example to program it.
- With a 3.3 V microcontroller, power the LEDs from 4.5 V. At 5 V the data
  signal can be too low for them.
- Use only 0 and 255: green `0, 255, 0`, blue `0, 0, 255`, magenta
  `255, 0, 255`. Values in between, or a library's brightness setting, make
  the LED flicker. If a ball looks white, use a shorter `--exposure`.

## See how well the balls are found

1. Put the laptop near the TV, its webcam facing the player.
2. Start it. `--display` takes the TV's name; a wrong name lists the ones
   there are.

       cd experiments/balls
       uv run boresight-balls my-gun.toml --show-balls --display HDMI-A-1

   For painted balls add `--exposure 15`.
3. For the first six seconds, stand where you will play and keep the gun out
   of the camera's sight, behind your back.
4. Then point the gun at the screen with every ball in view. The names
   appear beside the balls once they are found.
5. Aim around for a while, with something bright and colourful on the TV,
   then press `Esc`. `R` learns the colours again. The terminal shows the results:

       green: seen in 100% of the pictures, 29 px wide, shakes 0.10 px, hue 120, lit

What the numbers mean:

- **seen in** should be 100% while no hand covers the ball.
- **shakes** is how much the ball's centre jumps from picture to picture,
  not counting smooth movement. In simulation 0.15 px gives about 3 mm of
  jitter on a 55-inch TV from 2 m, and 0.4 px about 7 mm. Lay the gun down
  to measure it without your hand.

If a ball is not found:

- the picture is black: a longer `--exposure`, or more light in the room
- a lit ball is all white: a shorter exposure, or a dimmer LED
- something else is taken for a ball: press `R` to learn again, and keep
  still while the picture of the room is taken

While it runs, the webcam's exposure, gain and white balance are fixed. The
old settings come back when it ends. Pictures and sound stay in memory:
nothing is saved or sent.

## Play

Fix the trigger to the gun first: see [below](#the-trigger). Then:

    uv run boresight-balls my-gun.toml --display HDMI-A-1

1. The program says how wide it takes the screen to be. Many TVs get that
   wrong. If yours does, measure the picture's width and add
   `--screen-width 1210`, in millimetres.
2. It learns the balls' colours, as above.
3. Press the key that will be the trigger. With `--bam`, shout BAM five
   times, with a pause after each one.
4. **Calibrate.** Aim at each of the five targets as carefully as you can and
   shoot. There is no hurry: your own sighting is the largest error. Then
   take a step to the side and back, shoot once to say you are ready, and
   shoot the same targets from there.
5. **Check.** Shoot eight targets with the aim hidden, step aside, and shoot
   them again.
6. The results appear on screen and in the terminal. Then a green dot follows
   the gun, and a red ring marks each shot.

To play, add `--play`. It skips the check, the window goes away after the
calibration, and the gun moves the real cursor. Ctrl+C in the terminal stops
it. Moving the cursor needs access to `/dev/uinput`, as the server does: see
"/dev/uinput permission" in the [main README](../../README.md).

When fewer than three balls are seen there is no aim, and a held button is
let go. Pull the trigger again once they are back.

Keys on the computer's own keyboard, while the window is there: `C`
calibrate again, `R` learn the colours again, `B` learn BAM again, `Esc`
quit.

### What the results mean

    Aim with the dot hidden:
    from here: usually 8 mm off, worst 18 mm, jitter 3.5 mm
    after a step aside: usually 9 mm off, worst 21 mm, jitter 3.6 mm

These are made-up numbers, about what a simulated player gets who sights
10 mm off on a 55-inch TV from 2 m. The first line compares with the
bare-hand experiment's. The second is what a bare hand cannot do.

If the program says that a distance in your file does not fit, measure it
again: it plays on with the better one, but a wrong file makes finding the
balls harder.

## The trigger

### A 2% Milk, or another small USB keyboard

Fix it to the grip and run its cable to the laptop. If a 2% Milk is
connected it is used without an option. For any other keyboard give its USB
numbers, as `lsusb` shows them: `--keyboard 1234:abcd`.

- One key shoots, and can be held.
- Any other key, held for two seconds, starts the calibration again, also
  during a game.
- The program takes the keyboard for itself while it runs, so its keys do
  not type into the game. **Do not choose the keyboard you type on.**

The program may not read a keyboard until you allow it. It prints the line
to add. For a 2% Milk:

    echo 'SUBSYSTEM=="input", KERNEL=="event*", ATTRS{idVendor}=="5342", ATTRS{idProduct}=="3225", TAG+="uaccess"' |
      sudo tee /etc/udev/rules.d/70-boresight-trigger.rules
    sudo udevadm control --reload

Then plug the keyboard in again. This allows that keyboard only. Joining the
`input` group would work too, but then every program you run could read
every keyboard, passwords included.

### BAM

`--bam` shoots by shouting, with or without a keyboard. A shot goes back to
where you aimed when the shout began. It cannot be held. It works as in the
[bare-hand experiment](../hand/README.md#how-well-bam-works), which also says
how well, and downloads the same 2 MB of models at first use.

## Options

- `--exposure MS`: how long each picture is lit. 5 ms if not given
- `--screen-width MM`: how wide the picture on the screen is
- `--keyboard USB`: another trigger keyboard, or `none` to leave a 2% Milk
  alone
- `--bam`: shoot by shouting. Needs `parec` or `pw-record`, which desktops
  with PulseAudio or PipeWire have
- `--mic NAME`: another microphone, by its name in `pactl list short sources`
- `--play`: move the real cursor
- `--show-balls`: only show how well the balls are found
- `--camera 1`: another webcam, or a video file to replay
- `--size 1280x720`: a smaller camera picture

## Limits

- The webcam's lens is taken to be free of distortion. Near the edges of its
  picture that costs some accuracy.
- The cursor trails the gun by the webcam's delay, roughly 50 to 100 ms.
- One player, and Linux only.

## Tests

    uv run pytest

They run on drawn pictures of a room, a player and a gun, blurred, noisy and
compressed as a webcam's are. On those, the centres of lit balls are about
0.1 px off, and 0.2 px when the gun moves. Unlit balls look about 0.7 px
higher than they are, because of the light from above, but all of them
together, which hardly changes where the gun points. Real pictures will be
worse; how much is what `--show-balls` is for.

The calibration is tested with 14 simulated players whose ruler is 3 mm out,
whose webcam's focal length is 15% off, and who sight 10 mm off. Half of them
get an aim within about 8 mm, and within about 9 mm after a step aside.
Single players range from 3 to 26 mm.
