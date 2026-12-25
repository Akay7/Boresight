# Coloured-ball gun experiment

Aim at a TV with any gun that carries a few coloured table tennis balls,
seen by a laptop's own webcam: no markers, and no camera on the gun. Like
the [bare-hand experiment](../hand/README.md) it is an alternative to the
marker stack, not a replacement for it.

**It does not aim yet.** What works so far is finding the balls. Try that
first: everything else depends on how well your webcam sees them in your
room.

## The gun

- **Three balls of different colours**, or four. With four, the aim will
  survive a hand covering one of them.
- **One at the muzzle, the others further back and out to the sides**, at
  least 8 cm behind it; 20 cm is better. Two balls, or balls side by side,
  cannot show where the gun points.
- **Fixed firmly.** A ball that wobbles moves the aim.
- **Lit from inside**, if you can: a white ball with a small coloured LED in
  it. The webcam can then use short exposures, which stop the blur of a
  moving gun and keep the TV's light out of the colours. Run the LEDs from
  a battery and a resistor. A dimmer makes them flicker.
- Painted balls work too, in a bright room.
- **Green, blue and magenta** are far apart and unlike skin. Orange is close
  to skin. Do not wear the colour of a ball.

Copy [gun.toml](gun.toml) and change it to your gun: the colours, which ball
is at the muzzle, and the distances between the centres of every two balls.
The easy way to measure is from the left edge of one ball to the left edge
of the other. A few millimetres off do not matter.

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
   then press `Esc`. The terminal shows the results:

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

Keys: `R` learn the colours again, `Esc` quit.

While it runs, the webcam's exposure, gain and white balance are fixed. The
old settings come back when it ends. Pictures stay in memory: nothing is
saved or sent.

## Options

- `--exposure MS`: how long each picture is lit. 5 ms if not given
- `--camera 1`: another webcam, or a video file to replay
- `--size 1280x720`: a smaller camera picture

## Tests

    uv run pytest

They run on drawn pictures of a room, a player and a gun, blurred, noisy and
compressed as a webcam's are. On those, the centres of lit balls are about
0.1 px off, and 0.2 px when the gun moves. Unlit balls look about 0.7 px
higher than they are, because of the light from above, but all of them
together, which hardly changes where the gun points. Real pictures will be
worse; how much is what `--show-balls` is for.
