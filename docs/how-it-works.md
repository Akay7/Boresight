# How it works

Why Boresight is built as it is, and what has been measured. You need none of
this to play.

## The idea

The light guns of the 1980s timed the beam of a tube television, and a flat
screen has no beam. Today's ready-made replacements use infrared lights, or a
white border round the picture. Boresight uses tags that a camera on the gun
can recognise:

1. Eight tags, each with its own number, sit at known places round the screen.
2. The camera sees some of them. Each gives four points: its corners.
3. From those points comes the exact relation between the camera's picture and
   the plane of the screen (a homography), perspective included.
4. The middle of the camera's picture, taken through that relation, is the
   place you aim at.
5. It is smoothed, and becomes the position of the mouse.

One tag is enough to compute an answer, but not a good one. What counts is
whether the tags in view surround the point you aim at: see
[Accuracy](#accuracy).

## From picture to cursor

    grayscale
      -> find square shapes, read their bits, match the number   (OpenCV ArUco)
      -> refine each corner to a fraction of a pixel
      -> undo the lens's bend, for the corners only
      -> homography from all corners, outliers rejected (RANSAC)
      -> the picture's centre, in screen millimetres
      -> smoothing
      -> cursor

The tags are from OpenCV's `DICT_4X4_50`. It has the fewest cells, so the
largest ones for a given tag, and that decides from how far a tag can be read.
AprilTag 36h11 is more reliable, but needs a larger tag for the same distance.

Two steps look optional and are not:

- **Refining the corners.** With whole pixels the cursor shakes by 15 to 20
  screen pixels at rest; refined, by 2 to 3.
- **Undoing the lens for the corners, not the picture.** There are 32 corners
  and hundreds of thousands of pixels.

While a gun's tags stay in view and at least 36 pixels wide, the server
searches a picture of half the size and refines the corners in the full one.
It falls back to a full search on any miss, and at least every 10 frames. On
one core that takes a 1080p picture from 27 to 5 ms, and a phone's 720p one
from 3.3 to 2.1 ms. Tags as small as an ESP32-CAM sees always get the full
search. `--full-frame-detection` turns it off.

What the server does with a picture that gives no clean answer:

| Case | What happens |
| --- | --- |
| No tags, or too few corners | The last aim is [held for a moment](#when-the-markers-are-lost), and then the cursor stops |
| The tags do not surround the aim | The cursor moves, and the phone marks the aim as extrapolated. It is often still right, and up close it is all there is |
| The aim is off the screen | The cursor stops at the edge |
| A tag that is not in the layout | It is ignored |

## Accuracy

Measured on rendered pictures of a 1220x686 mm screen with 80 mm tags, seen by
a 1280x720 camera with a 45° lens, with blur, noise and JPEG added. They were
not measured with a real camera.

### How many tags, and which

Every choice of tags, in each of 20 frames (5100 combinations):

| Tags used | Aim error |
| --- | --- |
| All 8 | 1.4 mm median, 1.5 mm at most |
| The 4 corners | 1.4 mm median, 1.5 mm at most |
| 2, on opposite sides | 2.3 mm median, 6.1 mm at most |
| 2, on the same side | 7.9 mm median, 24.2 mm at most |
| 1 | 13.5 mm median, up to 132 mm |

Between the tags an error stays small. Outside them it grows with distance,
and one tag covers 80 mm of a screen 1220 mm wide. (Before corners were
refined, two tags on one side gave 17.5 mm median and 488 mm at most, and one
tag up to 1017 mm. Refining shrinks the error that is magnified, not the
magnifying.)

So each answer says whether the aim lies inside the tags used, and how far
outside. Every answer inside was within 3.0 mm. One outside is not
necessarily wrong, only not guaranteed.

**How well the corners fit says nothing about the aim.** One tag has four
corners, which always fit perfectly, just when the aim is least certain.

Better aim from one or two tags would need the camera's position in space,
worked out from a tag's known size. [Lens calibration](settings.md#calibrate-the-lens)
measures what that needs; the rest is not built.

### Distance

Aiming at the middle of the screen, from straight ahead:

| Camera distance | Tags found | Aim error |
| --- | --- | --- |
| 700, 1000, 1400 mm | 0 | No aim |
| 1800 mm | 2 | 0.8 mm |
| 2200, 2600, 3000 mm | 8 | 1.0, 1.2, 1.3 mm |

Up close the camera's view is narrower than the screen, so tags outside the
picture are out of sight. No software changes that. Tags on the screen, or a
second ring of tags, do.

## What goes wrong in practice

**Exposure** is the main problem for printed tags. Paper beside a bright
screen in a dark room comes out black, because the camera sets itself for the
screen. Keep some light on the tags, and use matte paper. The phone's page
asks for a short, fixed exposure where the browser allows it; the ESP32-CAM's
is set in [setup mode](esp32-cam.md#setup-mode). Tags on the screen glow, and
do not have this problem.

**Motion blur.** A fast swing smears the tags until they cannot be read. A
shorter exposure helps, and needs more light.

**Delay.** Wi-Fi adds some, and loses a frame now and then. Measure first: the
phone shows the round trip. 5 GHz, or a USB cable, is the first thing to try.
The PC's own part is small: about 5 ms to unpack a 1280x720 picture and 5 ms to
find the aim.

## Smoothing

A 1-euro filter smooths the aim. It is strict when the gun is still, so that
the noise of detection does not show, and loose when it swings, so that the
cursor does not lag. [Two settings](settings.md#less-lag-or-less-shake) shape
it. Each gun has a filter of its own, which survives a switch between printed
and on-screen markers.

It is timed by the camera. Each frame carries the moment it was taken, and the
filter uses the time between those moments. Timed by arrival, every hiccup of
the network would turn into a shake. Timestamps are compared only with the
same gun's last one. One that cannot be right (repeated, backwards, or more
than a second on) is replaced by the server's own measure for that frame.

`POST /cursor/move` is not smoothed: it puts the cursor exactly where asked.

## When the markers are lost

For 0.75 seconds (`hold_s`) the last aim is kept, so that a hand or a blur
does not count as lowering the gun. After that nothing is aiming.

On Linux the cursor is a virtual pen over a drawing tablet, as that can move
without clicking. It comes near with the first aim and leaves when the hold
runs out or the gun disconnects, so a trigger pulled while nothing aims clicks
nowhere, and your own mouse works normally. A pen left hovering kept the
window under it from taking the mouse's clicks, on KDE Plasma.

(The pen leaves once, for real, when it first arrives. Without that, libinput
1.32 takes a pen for gone 50 ms after its last event, and the cursor blinked
at the ESP32-CAM's 12 frames a second.)

## Where a shot lands

The cursor you see is the smoothed aim, which trails a fast swing. So a shot
does not go to the cursor. The trigger's message names the last picture the
gun sent. The server waits until that picture is worked out, at most 250 ms,
moves the cursor to its unsmoothed aim, and presses there. If that picture and
those within 100 ms of it gave no aim, the shot goes where the cursor is.

Holding the trigger holds the mouse button, so moving drags. Messages keep
their order: a quick tap is always a press, then a release. The button cannot
stay stuck. The server lets go when the gun disconnects, or sends nothing for
2 seconds.

## Two guns

There is one cursor, and one gun has it at a time:

- pulling a trigger takes it, from anyone;
- a free cursor goes to the first gun that sees the markers;
- the one that has it keeps it while its aim keeps coming. It loses it a
  second after its last aim, or at once when it disconnects.

The other guns are still followed, so a change of hands jumps straight to the
new gun's aim. The phone shows who has it in its **Cursor** row. The mouse
button is shared: while any gun holds its trigger, it is down.

## Late pictures are dropped

If pictures arrive faster than they can be worked out, the server keeps only
the newest. In a queue the delay would grow for as long as you play, and an
old picture is worth less than the one after it. The phone and the ESP32-CAM
do the same before they send. Every dropped one is counted.

## Moving the cursor

| System | How |
| --- | --- |
| Linux | A virtual pen, through uinput |
| Windows | `SendInput`, absolute, over all monitors |
| macOS | Quartz events |

There is no added delay, and games see an ordinary mouse. Nothing is a real
USB device, except [the Raspberry Pi gun](../deploy/pi/README.md) in its USB
mode.

### Games that ignore the cursor

Some games read only relative motion, or do so in fullscreen. Look for a light
gun mode in the game's own settings first; for one game tested (Blue Estate)
that was the answer.

Failing that, `rel_scale` sends relative motion too: the number of steps for
one sweep across the screen. It is off for a reason. Adding up small motions
adds up their errors, and the aim drifts into a corner sooner or later, which
is what happened when it was tried. Use it for one game, and turn it off
again.
