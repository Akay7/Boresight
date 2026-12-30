# Hand tracking experiment

Aim at a TV with a bare hand, seen by a laptop's own webcam, and shoot by
shouting BAM: no gun, no markers. An alternative to the marker stack, not a
replacement for it.

## Run it

1. Put the laptop near the TV, its webcam facing the player, and connect
   the TV as a display.
2. Start it on the TV. `--display` takes the output's name; a wrong name
   lists the ones there are.

       cd experiments/hand
       uv run boresight-hand --display HDMI-A-1 --bam

3. Shout BAM five times, with a pause after each one. Shout as you will in
   the game: talk at normal loudness does not shoot later.
4. Point at each target with your index finger and hold still. The first
   five calibrate, the next eight measure the aim with the dot hidden.
5. The results appear on screen and in the terminal. Then a green dot
   follows your hand, and a red ring marks each shot.

To play, add `--play`. It skips the measuring, the window goes away after
the calibration, and your hand moves the real cursor. BAM clicks where you
aimed when you began to shout. Ctrl+C in the terminal stops it. Moving the
cursor needs access to `/dev/uinput`, as the server does: see "/dev/uinput
permission" in the [main README](../../README.md).

Keep your head in one place. Sighting along a finger depends on where the
eye is, so moving your head moves the aim until you calibrate again.

Keys, while the window is there: `1` fingertip, `2` knuckle, `3` palm, `C`
calibrate again, `B` learn BAM again, `Esc` quit.

The first run downloads the models (8 MB for the hand, 2 MB for the voice)
to `~/.cache/boresight-hand`. Pictures and sound stay in memory: nothing is
saved or sent.

## Options

- `--bam`: shoot by shouting. Needs `parec` or `pw-record`, which desktops
  with PulseAudio or PipeWire have
- `--mic NAME`: another microphone, by its name in `pactl list short sources`
- `--play`: move the real cursor
- `--camera 1`: another webcam, or a video file to replay
- `--size 1280x720`: a smaller camera picture
- `--npu DIR`: run the hand models on an AMD NPU. Does not work yet, see below

## How well BAM works

It learns from your five shouts, so any short word in any language will do.
It decides 0.3 s after a shout begins, and the click then goes back to where
you aimed at that moment.

Nobody has recorded many people shouting BAM, so it was measured on short
words from [Speech Commands](https://arxiv.org/abs/1804.03209), learning
from three or four recordings of each: it heard 75% of them, and took 4% of
other words for the learned one. Those recordings are spoken, not shouted,
and all at one loudness, so that says nothing about the loudness check.

Game sound from the TV can still set it off. If it does, turn it down or
use a headset's microphone with `--mic`.

## The NPU

**Hand tracking does not work on an AMD NPU yet**, and does not need one: on
a Ryzen AI Max+ 395 the CPU runs the hand model in about 0.5 ms and the palm
model in about 3 ms, 30 times a second. Tried there with Ryzen AI 1.9.0, in
December 2026:

| Model | On the NPU |
| --- | --- |
| AMD's own test model | right, 1.6 ms (7 ms on the CPU) |
| Palm detector | right within 2%, 8 ms: slower than the CPU |
| Hand landmarks | times out, then wrong answers without an error |
| Hand landmarks, opset 17 | the same |
| Hand landmarks, INT8 | wrong answers, 8 ms |

`--npu DIR` is there to try again with a newer release. It compares the
NPU's answers with the CPU's when it starts, and stops if they differ, as
they do now. To set it up:

1. Allow your user to lock memory: the NPU's driver locks a 64 MB buffer,
   more than the usual 8 MB limit, and a rootless container cannot raise the
   limit itself. This lifts it for every user's session:

       sudo mkdir -p /etc/systemd/system/user@.service.d
       printf '[Service]\nLimitMEMLOCK=infinity\n' |
         sudo tee /etc/systemd/system/user@.service.d/memlock.conf

   Reboot, then check that `ulimit -l` prints `unlimited`.

2. Read [AMD's licence](https://ryzenai.docs.amd.com/en/latest/licenses.html),
   and if you accept it:

       npu/install.sh --accept-amd-licence DIR

   It downloads 12 GB and needs about 45 GB while installing. The runtime
   goes into DIR (27 GB) and runs in a Podman container, so nothing is
   installed on the system. The host needs Podman and the `amdxdna` kernel
   driver, which provides `/dev/accel/accel0`.

3. Run `uv run boresight-hand --npu DIR`. The first time, it compiles the
   models, which takes about 8 minutes.

The container runs without a network, and with SELinux separation turned off
(`label=disable`), which otherwise keeps it from the NPU.

## Tests

    uv run pytest

They cover the geometry, the calibration, the search and tracking, the
shouts, the clicks and the window, with a simulated player. They do not run
the models, the camera, the microphone or the NPU, and do not move the
cursor.

## Models and data

- Hand: MediaPipe's palm detector and hand landmarker, from
  [OpenCV Zoo](https://github.com/opencv/opencv_zoo). Apache-2.0.
- Voice: Google's [speech embedding](https://arxiv.org/abs/2002.01322)
  (Apache-2.0), as converted by
  [openWakeWord](https://github.com/dscripka/openWakeWord).
- `voice_space.npz` was made by `tools/fit_voice.py` from Google's Speech
  Commands v0.02, which is under CC BY 4.0.
